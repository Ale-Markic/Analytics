"""
Exportador de Base de Datos Compartible — Handball Tactical Analytics (Muñiz)

Lee storage/handball.db (en modo solo lectura, nunca la modifica)
y genera una carpeta lista para compartir (Drive / Google Sheets / WhatsApp / Excel):

  base_datos_muniz/
    - Base_Datos_Muniz.xlsx            (7 hojas formateadas)
    - base_datos_muniz.json            (respaldo portable JSON)
    - diccionario_jugadores.json       (editable para nombres de jugadores)
    - csv/
        partidos.csv
        eventos.csv
        jugadores_muniz.csv
        rivales_vs_muniz.csv
    - reportes_html/
        Dashboard_<Partido>.html       (100% offline, interactivo + imprimir PDF)
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT_DIR = Path(__file__).resolve().parent
DB_PATH = ROOT_DIR / "storage" / "handball.db"
OUT_DIR = ROOT_DIR / "base_datos_muniz"
CSV_DIR = OUT_DIR / "csv"
HTML_DIR = OUT_DIR / "reportes_html"
PLAYERS_DICT_PATH = OUT_DIR / "diccionario_jugadores.json"
EXCEL_PATH = OUT_DIR / "Base_Datos_Muniz.xlsx"
JSON_PATH = OUT_DIR / "base_datos_muniz.json"

TARGET_TEAM = "Muñiz"

ZONE_LABELS = {
    1: "Arriba-Izq",
    2: "Arriba-Centro",
    3: "Arriba-Der",
    4: "Medio-Izq",
    5: "Medio-Centro",
    6: "Medio-Der",
    7: "Abajo-Izq",
    8: "Abajo-Centro",
    9: "Abajo-Der",
}

ORIG_LABELS = {
    "6m_centro": "6m Centro",
    "6m_izq": "6m Izquierda",
    "6m_der": "6m Derecha",
    "9m_centro": "9m Centro",
    "9m_izq": "9m Izquierda",
    "9m_der": "9m Derecha",
    "extremo_izq": "Extremo Izq.",
    "extremo_der": "Extremo Der.",
    "7m": "7 metros",
    "campo_propio": "Campo propio",
}

PLAY_LABELS = {
    "extremo_der": "Extremo Der.",
    "extremo_izq": "Extremo Izq.",
    "lanzamiento_exterior_9m": "Lanzamiento 9m",
    "penetracion_1v1": "Penetración 1v1",
    "contraataque_directo": "Contraataque directo",
    "contraataque_segunda_oleada": "2.ª oleada",
    "7_metros": "7 metros",
    "arco_vacio": "Arco vacío",
    "pivote": "Pivote",
    "cruce": "Cruce",
    "otro": "Otro / Rebote",
}

OUT_LABELS = {
    "gol": "Gol",
    "atajada": "Atajada",
    "palo": "Palo",
    "afuera": "Afuera",
    "falta": "Bloq./Falta",
}

DEFAULT_PLAYER_NAMES: dict[str, Any] = {
    "Muñiz": {
        "5": "Felipe Pérez",
        "9": "Ramiro Méndez",
        "10": "Joaquín López",
        "13": "Máximo Fiumara",
        "20": "Marcelo Marasca",
        "28": "Gómez",
        "47": "Marcos Barreiro",
        "73": "Altamiranda*",
        "76": "Tomás Altamiranda",
    },
    "Grilli": {
        "6": "Strólogo / Strollogo",
        "9": "Catanzariti / Pivote #9",
        "17": "Germán Magrone",
        "22": "Mikel Tursun",
        "30": "Gavilán",
        "77": "Santiago Pereira",
    },
    "San marcos": {
        "9": "Manríquez",
        "12": "Benjamín Fernández",
        "16": "Javier Abraham",
        "18": "Toro",
        "25": "Aburto",
        "31": "Alexander Ormabuena",
    },
    "por_partido": {
        "Final copa andina": {
            "Muñiz": {
                "10": "Caliri",
                "13": "Felipe Ferrari",
                "15": "Dante Ferro",
                "18": "Alejo Gomar",
                "19": "Juan Ivarola / Rivarola",
                "26": "Santiago Méndez",
                "38": "Bernardo González",
            }
        }
    },
}


def pct(num: int, den: int) -> float:
    return round((num / den) * 100.0, 1) if den > 0 else 0.0


def fmt_mmss(seconds: float | None) -> str:
    if seconds is None:
        return "00:00"
    total = int(round(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


def safe_filename(name: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]+', "_", name.strip())
    return re.sub(r"\s+", "_", cleaned)


def load_or_create_player_dict() -> dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if PLAYERS_DICT_PATH.exists():
        return json.loads(PLAYERS_DICT_PATH.read_text(encoding="utf-8"))
    PLAYERS_DICT_PATH.write_text(
        json.dumps(DEFAULT_PLAYER_NAMES, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return DEFAULT_PLAYER_NAMES


def resolve_player_name(
    player_dict: dict[str, Any],
    team_name: str,
    number: int | None,
    match_title: str | None = None,
) -> str:
    if number is None:
        return "Sin dorsal asignado"
    num_key = str(number)
    if match_title:
        per_match = player_dict.get("por_partido", {})
        if isinstance(per_match, dict):
            match_map = per_match.get(match_title, {})
            if isinstance(match_map, dict):
                override = match_map.get(team_name, {})
                if isinstance(override, dict) and num_key in override:
                    return str(override[num_key])
    team_map = player_dict.get(team_name, {})
    if isinstance(team_map, dict):
        return str(team_map.get(num_key, ""))
    return ""


def read_database() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"No se encontró la base de datos en {DB_PATH}")
    uri = f"file:{DB_PATH.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        cur = con.cursor()
        matches = [
            dict(r)
            for r in cur.execute(
                "SELECT id, title, source, status, duration_seconds, match_date, created_at FROM matches ORDER BY match_date, id"
            )
        ]
        teams_by_match: dict[int, list[dict[str, Any]]] = defaultdict(list)
        for t in cur.execute("SELECT id, match_id, name, jersey_color, side FROM teams ORDER BY id"):
            teams_by_match[t["match_id"]].append(dict(t))
        for m in matches:
            m["teams"] = teams_by_match.get(m["id"], [])

        events = [
            dict(r)
            for r in cur.execute(
                """
                SELECT e.id, e.match_id, m.title AS match_title,
                       e.segment_id, s.segment_number, s.label AS segment_label,
                       e.team_id, t.name AS team_name, t.jersey_color AS team_color, t.side AS team_side,
                       e.player_number, e.timestamp_start, e.timestamp_end,
                       e.phase, e.event_category, e.play_type, e.shot_origin,
                       e.goal_zone, e.outcome, e.confidence,
                       e.verified_by_human, e.ai_notes
                FROM match_events e
                LEFT JOIN matches m ON e.match_id = m.id
                LEFT JOIN video_segments s ON e.segment_id = s.id
                LEFT JOIN teams t ON e.team_id = t.id
                ORDER BY e.match_id, e.timestamp_start, e.id
                """
            )
        ]
    finally:
        con.close()
    return matches, events


def is_shot(ev: dict[str, Any]) -> bool:
    return ev["event_category"] == "lanzamiento"


def is_target_team(name: str | None) -> bool:
    return (name or "").strip().lower() == TARGET_TEAM.lower()


def compute_player_rows(
    events: list[dict[str, Any]],
    player_dict: dict[str, Any],
    only_target: bool,
) -> list[dict[str, Any]]:
    grouped: dict[tuple[int, str, str], list[dict[str, Any]]] = defaultdict(list)
    meta: dict[tuple[int, str, str], dict[str, Any]] = {}

    for ev in events:
        if not is_shot(ev):
            continue
        tname = ev["team_name"] or "Sin equipo"
        if only_target and not is_target_team(tname):
            continue
        if (not only_target) and is_target_team(tname):
            continue
        pkey = "S/N" if ev["player_number"] is None else str(ev["player_number"])
        key = (ev["match_id"], tname, pkey)
        grouped[key].append(ev)
        meta[key] = {
            "match_id": ev["match_id"],
            "match_title": ev["match_title"] or f"Partido {ev['match_id']}",
            "team_name": tname,
            "player_number": ev["player_number"],
            "player_key": pkey,
        }

    rows: list[dict[str, Any]] = []
    for key, evs in grouped.items():
        m = meta[key]
        total = len(evs)
        ver = sum(1 for e in evs if e["verified_by_human"])
        goals = sum(1 for e in evs if e["outcome"] == "gol")
        saves = sum(1 for e in evs if e["outcome"] == "atajada")
        posts = sum(1 for e in evs if e["outcome"] == "palo")
        misses = sum(1 for e in evs if e["outcome"] == "afuera")
        fouls = sum(1 for e in evs if e["outcome"] == "falta")
        on_target = goals + saves

        zones = {z: {"s": 0, "g": 0} for z in range(1, 10)}
        no_zone = 0
        for e in evs:
            z = e["goal_zone"]
            if isinstance(z, int) and 1 <= z <= 9:
                zones[z]["s"] += 1
                if e["outcome"] == "gol":
                    zones[z]["g"] += 1
            else:
                no_zone += 1

        top_zone = "—"
        best_count = max(zones[z]["s"] for z in range(1, 10))
        if best_count > 0:
            tz = next(z for z in range(1, 10) if zones[z]["s"] == best_count)
            top_zone = f"Z{tz} ({best_count})"

        goal_zones = ", ".join(f"Z{z}:{zones[z]['g']}" for z in range(1, 10) if zones[z]["g"] > 0) or "—"

        row: dict[str, Any] = {
            "partido": m["match_title"],
            "equipo": m["team_name"],
            "dorsal": m["player_key"],
            "nombre": resolve_player_name(player_dict, m["team_name"], m["player_number"], m["match_title"]),
            "lanzamientos": total,
            "verificados": ver,
            "goles": goals,
            "atajadas": saves,
            "palos": posts,
            "afuera": misses,
            "bloq_falta": fouls,
            "pct_gol": pct(goals, total),
            "pct_a_puerta": pct(goals, on_target) if on_target > 0 else 0.0,
            "zona_mas_tirada": top_zone,
            "goles_por_zona": goal_zones,
            "sin_zona": no_zone,
            "_sort_num": 999 if m["player_number"] is None else m["player_number"],
        }
        for z in range(1, 10):
            row[f"Z{z}"] = f"{zones[z]['g']}/{zones[z]['s']}" if zones[z]["s"] > 0 else ""
        rows.append(row)

    rows.sort(key=lambda r: (r["partido"], r["equipo"], -r["lanzamientos"], -r["goles"], r["_sort_num"]))
    for r in rows:
        r.pop("_sort_num", None)
    return rows


def compute_match_summary(matches: list[dict[str, Any]], events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for m in matches:
        mevs = [e for e in events if e["match_id"] == m["id"]]
        m_shots = [e for e in mevs if is_shot(e) and is_target_team(e["team_name"])]
        r_shots = [e for e in mevs if is_shot(e) and not is_target_team(e["team_name"])]
        rival_team = next((t for t in m["teams"] if not is_target_team(t["name"])), None)
        muniz_team = next((t for t in m["teams"] if is_target_team(t["name"])), None)

        m_goals = sum(1 for e in m_shots if e["outcome"] == "gol")
        r_goals = sum(1 for e in r_shots if e["outcome"] == "gol")
        m_ver = sum(1 for e in m_shots if e["verified_by_human"])
        r_ver = sum(1 for e in r_shots if e["verified_by_human"])

        m_turn = sum(1 for e in mevs if e["event_category"] == "perdida" and is_target_team(e["team_name"]))
        r_turn = sum(1 for e in mevs if e["event_category"] == "perdida" and not is_target_team(e["team_name"]))
        m_sanc = sum(1 for e in mevs if e["event_category"] == "sancion" and is_target_team(e["team_name"]))
        r_sanc = sum(1 for e in mevs if e["event_category"] == "sancion" and not is_target_team(e["team_name"]))

        if m_goals > r_goals:
            result = "Victoria Muñiz"
        elif m_goals < r_goals:
            result = f"Victoria {rival_team['name'] if rival_team else 'Rival'}"
        else:
            result = "Empate"

        date_str = str(m["match_date"])[:10] if m.get("match_date") else ""
        rows.append(
            {
                "id_partido": m["id"],
                "fecha": date_str,
                "partido": m["title"],
                "rival": rival_team["name"] if rival_team else "—",
                "color_muniz": muniz_team["jersey_color"] if muniz_team else "—",
                "color_rival": rival_team["jersey_color"] if rival_team else "—",
                "goles_muniz": m_goals,
                "goles_rival": r_goals,
                "resultado": result,
                "lanz_muniz": len(m_shots),
                "verif_muniz": f"{m_ver}/{len(m_shots)}",
                "pct_gol_muniz": pct(m_goals, len(m_shots)),
                "lanz_rival": len(r_shots),
                "verif_rival": f"{r_ver}/{len(r_shots)}",
                "pct_gol_rival": pct(r_goals, len(r_shots)),
                "perdidas_muniz": m_turn,
                "perdidas_rival": r_turn,
                "sanciones_muniz": m_sanc,
                "sanciones_rival": r_sanc,
                "total_eventos": len(mevs),
            }
        )
    return rows


def compute_zone_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    match_titles = sorted({e["match_title"] or f"Partido {e['match_id']}" for e in events})
    for mtitle in match_titles:
        for perspective, fn in [
            ("Muñiz en ataque", lambda e: is_target_team(e["team_name"])),
            ("Rivales en ataque (arco Muñiz)", lambda e: not is_target_team(e["team_name"])),
        ]:
            subset = [e for e in events if (e["match_title"] or f"Partido {e['match_id']}") == mtitle and is_shot(e) and fn(e)]
            for z in range(1, 10):
                zs = [e for e in subset if e["goal_zone"] == z]
                g = sum(1 for e in zs if e["outcome"] == "gol")
                a = sum(1 for e in zs if e["outcome"] == "atajada")
                p = sum(1 for e in zs if e["outcome"] == "palo")
                af = sum(1 for e in zs if e["outcome"] == "afuera")
                on_t = g + a
                rows.append(
                    {
                        "partido": mtitle,
                        "perspectiva": perspective,
                        "cuadrante": f"Z{z}",
                        "ubicacion": ZONE_LABELS[z],
                        "lanzamientos": len(zs),
                        "goles": g,
                        "atajadas": a,
                        "palos": p,
                        "afuera": af,
                        "pct_gol": pct(g, len(zs)),
                        "pct_atajada": pct(a, on_t) if on_t > 0 else 0.0,
                    }
                )
    return rows


def compute_origin_play_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dim_name, field, labels in [
        ("Origen", "shot_origin", ORIG_LABELS),
        ("Tipo de jugada", "play_type", PLAY_LABELS),
    ]:
        buckets: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
        for e in events:
            if not is_shot(e):
                continue
            val = e.get(field) or "sin_dato"
            buckets[(e["match_title"] or f"Partido {e['match_id']}", e["team_name"] or "Sin equipo", val)].append(e)
        for (mtitle, tname, val), evs in sorted(buckets.items(), key=lambda x: (x[0][0], x[0][1], -len(x[1]))):
            g = sum(1 for e in evs if e["outcome"] == "gol")
            a = sum(1 for e in evs if e["outcome"] == "atajada")
            p = sum(1 for e in evs if e["outcome"] == "palo")
            other = len(evs) - g - a - p
            rows.append(
                {
                    "partido": mtitle,
                    "equipo": tname,
                    "dimension": dim_name,
                    "categoria": labels.get(val, val),
                    "lanzamientos": len(evs),
                    "goles": g,
                    "atajadas": a,
                    "palos": p,
                    "afuera_bloq": other,
                    "pct_gol": pct(g, len(evs)),
                }
            )
    return rows


def compute_audit_rows(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    for e in events:
        note = e.get("ai_notes") or ""
        tname = e.get("team_name") or ""
        pnum = e.get("player_number")
        mmss = fmt_mmss(e.get("timestamp_start"))
        seg = e.get("segment_label") or f"Seg {e.get('segment_number')}"

        if not e["verified_by_human"]:
            alerts.append(
                {
                    "tipo": "Sin verificar",
                    "partido": e["match_title"],
                    "equipo": tname,
                    "id_evento": e["id"],
                    "momento": f"{seg} {mmss}",
                    "detalle": f"{e['event_category']} · #{pnum if pnum is not None else 'S/N'} · {e.get('outcome') or '—'} — {note}",
                }
            )
        if is_shot(e) and pnum is None:
            alerts.append(
                {
                    "tipo": "Lanzamiento sin dorsal (S/N)",
                    "partido": e["match_title"],
                    "equipo": tname,
                    "id_evento": e["id"],
                    "momento": f"{seg} {mmss}",
                    "detalle": f"{OUT_LABELS.get(e['outcome'] or '', e.get('outcome') or '—')} en Z{e['goal_zone'] or '-'} — {note}",
                }
            )
        if is_shot(e) and e.get("goal_zone") is None:
            alerts.append(
                {
                    "tipo": "Lanzamiento sin cuadrante",
                    "partido": e["match_title"],
                    "equipo": tname,
                    "id_evento": e["id"],
                    "momento": f"{seg} {mmss}",
                    "detalle": f"#{pnum if pnum is not None else 'S/N'} · {OUT_LABELS.get(e['outcome'] or '', e.get('outcome') or '—')} — {note}",
                }
            )
        # Check dorsal discrepancy in note, e.g. "(47)" or "(#47)" while player_number is 5
        if is_shot(e) and pnum is not None and is_target_team(tname):
            nums_in_note = [int(x) for x in re.findall(r"\(#?(\d{1,2})\)", note)]
            if nums_in_note and pnum not in nums_in_note and not any(x == 1 and "Pereira" in note for x in nums_in_note):
                alerts.append(
                    {
                        "tipo": "Posible discrepancia dorsal/nota",
                        "partido": e["match_title"],
                        "equipo": tname,
                        "id_evento": e["id"],
                        "momento": f"{seg} {mmss}",
                        "detalle": f"Dorsal asignado: #{pnum}, pero la nota menciona #{nums_in_note} — {note}",
                    }
                )
        if is_shot(e) and is_target_team(tname) and pnum == 73 and "Altamiranda" in note:
            alerts.append(
                {
                    "tipo": "Posible dorsal duplicado (#73 vs #76)",
                    "partido": e["match_title"],
                    "equipo": tname,
                    "id_evento": e["id"],
                    "momento": f"{seg} {mmss}",
                    "detalle": f"Altamiranda figura como #73 aquí y como #76 en otros eventos — {note}",
                }
            )
    return alerts


def write_csv(path: Path, rows: list[dict[str, Any]], headers: list[tuple[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([label for _, label in headers])
        for r in rows:
            writer.writerow([r.get(k, "") for k, _ in headers])


def style_sheet(
    ws: Any,
    rows: list[dict[str, Any]],
    headers: list[tuple[str, str]],
    pct_cols: set[str] | None = None,
    title: str | None = None,
) -> None:
    pct_cols = pct_cols or set()
    header_fill = PatternFill("solid", fgColor="1E293B")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    zebra_fill = PatternFill("solid", fgColor="F8FAFC")
    green_fill = PatternFill("solid", fgColor="DCFCE7")
    yellow_fill = PatternFill("solid", fgColor="FEF9C3")
    red_fill = PatternFill("solid", fgColor="FEE2E2")
    thin = Side(border_style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    start_row = 1
    if title:
        ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max(1, len(headers)))
        tcell = ws.cell(row=1, column=1, value=title)
        tcell.font = Font(size=13, bold=True, color="0F172A")
        tcell.alignment = Alignment(vertical="center", horizontal="left")
        ws.row_dimensions[1].height = 24
        start_row = 2

    for ci, (_, label) in enumerate(headers, start=1):
        c = ws.cell(row=start_row, column=ci, value=label)
        c.fill = header_fill
        c.font = header_font
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = border
    ws.row_dimensions[start_row].height = 24

    for ri, r in enumerate(rows, start=start_row + 1):
        for ci, (key, _) in enumerate(headers, start=1):
            val = r.get(key, "")
            c = ws.cell(row=ri, column=ci, value=val)
            c.border = border
            if ri % 2 == 0:
                c.fill = zebra_fill
            if key in pct_cols and isinstance(val, (int, float)):
                c.number_format = '0.0"%"'
                c.alignment = Alignment(horizontal="right", vertical="center")
                if val >= 60:
                    c.fill = green_fill
                elif val >= 35:
                    c.fill = yellow_fill
                elif val > 0:
                    c.fill = red_fill
            elif isinstance(val, (int, float)):
                c.alignment = Alignment(horizontal="center", vertical="center")
            else:
                c.alignment = Alignment(vertical="center", wrap_text=(key in ("nota", "detalle", "notas")))

    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    if headers:
        last_col = get_column_letter(len(headers))
        last_row = max(start_row, start_row + len(rows))
        ws.auto_filter.ref = f"A{start_row}:{last_col}{last_row}"

    for ci, (key, label) in enumerate(headers, start=1):
        max_len = len(label)
        for r in rows[:200]:
            s = str(r.get(key, ""))
            if len(s) > max_len:
                max_len = len(s)
        ws.column_dimensions[get_column_letter(ci)].width = min(max(max_len + 3, 10), 48 if key in ("nota", "detalle") else 24)


def build_offline_dashboard_html(
    match: dict[str, Any],
    match_events: list[dict[str, Any]],
    player_dict: dict[str, Any],
) -> str:
    shots = [e for e in match_events if is_shot(e)]
    compact = []
    for e in shots:
        compact.append(
            {
                "id": e["id"],
                "team": e["team_name"] or "Sin equipo",
                "seg": e["segment_number"] or 1,
                "mmss": fmt_mmss(e["timestamp_start"]),
                "p": e["player_number"],
                "name": resolve_player_name(player_dict, e["team_name"] or "", e["player_number"], match["title"]),
                "out": e["outcome"] or "otro",
                "z": e["goal_zone"],
                "v": bool(e["verified_by_human"]),
                "orig": e["shot_origin"] or "sin_dato",
                "play": e["play_type"] or "otro",
                "note": (e["ai_notes"] or "").strip(),
            }
        )
    data_json = json.dumps(compact, ensure_ascii=False)
    generated_at = datetime.now().strftime("%d/%m/%Y %H:%M")
    title = match["title"]

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Dashboard · {title}</title>
<style>
  :root {{
    --bg:#0f172a; --card:#111827; --card2:#1e293b; --border:#334155;
    --text:#f1f5f9; --muted:#94a3b8; --primary:#10b981; --primary-ink:#052e16;
    --ok:#22c55e; --warn:#f59e0b; --bad:#ef4444; --save:#38bdf8;
  }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); font-size:14px; line-height:1.45; }}
  .wrap {{ max-width:1200px; margin:0 auto; padding:18px; }}
  .card {{ background:var(--card); border:1px solid var(--border); border-radius:16px; padding:16px; margin-bottom:16px; }}
  .row {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; justify-content:space-between; }}
  .controls {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
  select, button, input {{ font:inherit; font-size:12px; border-radius:10px; border:1px solid var(--border); background:var(--card2); color:var(--text); padding:7px 11px; }}
  button {{ cursor:pointer; font-weight:600; }}
  button.primary {{ background:var(--primary); color:var(--primary-ink); border-color:var(--primary); }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; margin-top:12px; }}
  .kpi {{ background:var(--bg); border:1px solid var(--border); border-radius:12px; padding:10px 12px; }}
  .kpi small {{ color:var(--muted); display:block; font-size:11px; }}
  .kpi strong {{ font-size:22px; font-variant-numeric:tabular-nums; }}
  .grid2 {{ display:grid; grid-template-columns:1.15fr 0.85fr; gap:16px; }}
  .players {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(265px,1fr)); gap:12px; }}
  .pcard {{ background:var(--card); border:1px solid var(--border); border-radius:14px; padding:13px; break-inside:avoid; page-break-inside:avoid; }}
  .goal {{ display:grid; grid-template-columns:repeat(3,1fr); gap:6px; border-top:6px solid var(--text); border-left:6px solid var(--text); border-right:6px solid var(--text); border-bottom:2px dashed var(--border); border-radius:6px; padding:8px; background:var(--bg); }}
  .zcell {{ border:1px solid var(--border); border-radius:10px; padding:10px 8px; text-align:left; background:var(--card); }}
  .zcell strong {{ font-size:19px; display:block; margin:2px 0; }}
  .mgoal {{ display:grid; grid-template-columns:repeat(3,1fr); gap:3px; border-top:4px solid var(--text); border-left:4px solid var(--text); border-right:4px solid var(--text); border-bottom:1px dashed var(--border); border-radius:4px; padding:4px; background:var(--bg); margin:8px 0; }}
  .mz {{ border:1px solid var(--border); border-radius:5px; padding:5px 2px; text-align:center; font-size:11px; font-variant-numeric:tabular-nums; }}
  .stats4 {{ display:grid; grid-template-columns:repeat(4,1fr); gap:5px; text-align:center; font-size:11px; margin:8px 0; }}
  .stats4 div {{ background:var(--bg); border:1px solid var(--border); border-radius:7px; padding:4px; }}
  table {{ width:100%; border-collapse:collapse; font-size:12px; }}
  th, td {{ border-bottom:1px solid var(--border); padding:7px 6px; text-align:left; }}
  th {{ color:var(--muted); font-size:11px; text-transform:uppercase; }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; }}
  .scroll {{ overflow-x:auto; }}
  .badge {{ display:inline-block; padding:2px 8px; border-radius:999px; font-size:11px; font-weight:600; background:var(--card2); border:1px solid var(--border); }}
  .bar {{ height:9px; border-radius:999px; background:var(--bg); border:1px solid var(--border); overflow:hidden; margin:4px 0; }}
  .bar > span {{ display:block; height:100%; }}
  h1 {{ margin:0; font-size:22px; }}
  h2 {{ margin:0 0 8px; font-size:16px; }}
  .muted {{ color:var(--muted); font-size:12px; }}
  @media (max-width:850px) {{ .grid2 {{ grid-template-columns:1fr; }} }}
  @media print {{
    @page {{ size:A4 portrait; margin:11mm; }}
    :root {{ --bg:#ffffff; --card:#ffffff; --card2:#f1f5f9; --border:#cbd5e1; --text:#0f172a; --muted:#475569; --ok:#15803d; --warn:#b45309; --bad:#b91c1c; --save:#0369a1; }}
    body {{ font-size:11px; }}
    .no-print {{ display:none !important; }}
    .card, .pcard {{ break-inside:avoid; page-break-inside:avoid; }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="row">
      <div>
        <span class="badge">Handball Tactical Analytics · Exportable Offline</span>
        <h1 style="margin-top:6px;">{title}</h1>
        <div class="muted">Generado el {generated_at} · Base de datos local de Muñiz</div>
      </div>
      <div class="controls no-print">
        <select id="sel-team" aria-label="Equipo"></select>
        <select id="sel-ver" aria-label="Verificación">
          <option value="ver">Solo verificados</option>
          <option value="all">Todos los lanzamientos</option>
        </select>
        <select id="sel-seg" aria-label="Tiempo">
          <option value="all">Partido completo</option>
          <option value="1">1.er Tiempo</option>
          <option value="2">2.do Tiempo</option>
        </select>
        <button class="primary" onclick="window.print()">Descargar / Imprimir PDF</button>
      </div>
    </div>
    <div id="kpis" class="kpis"></div>
  </div>

  <div class="grid2">
    <div class="card">
      <h2 id="hm-title">Mapa del Arco 3×3</h2>
      <div class="muted" style="margin-bottom:10px;">Vista frontal del lanzador hacia el arco rival · G = Gol · A = Atajada · P = Palo</div>
      <div id="goal-grid" class="goal"></div>
      <div id="unassigned" class="muted" style="margin-top:8px;"></div>
    </div>
    <div class="card">
      <h2>Altura y Sector del Arco</h2>
      <div id="zones-bars"></div>
      <h2 style="margin-top:16px;">Origen del Lanzamiento</h2>
      <div id="origin-bars"></div>
    </div>
  </div>

  <div class="card">
    <h2 id="players-title">Jugadores — Tarjetas Individuales 3×3 (G/L por cuadrante)</h2>
    <div id="player-cards" class="players"></div>
  </div>

  <div class="card">
    <h2>Tabla Comparativa</h2>
    <div class="scroll">
      <table>
        <thead><tr><th>Jugador</th><th class="num">Lanz.</th><th class="num">G</th><th class="num">A</th><th class="num">P</th><th class="num">Af/Bq</th><th class="num">% Gol</th><th class="num">% A pta.</th><th>Goles por zona</th></tr></thead>
        <tbody id="ptable"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>Registro de Lanzamientos (<span id="log-n">0</span>)</h2>
    <div class="scroll">
      <table>
        <thead><tr><th>Min</th><th>Jugador</th><th>Origen</th><th>Jugada</th><th>Zona</th><th>Resultado</th><th>Verif.</th><th>Nota</th></tr></thead>
        <tbody id="log"></tbody>
      </table>
    </div>
  </div>
</div>
<script>
const SHOTS = {data_json};
const ZLABELS = {json.dumps(ZONE_LABELS, ensure_ascii=False)};
const OLABELS = {json.dumps(ORIG_LABELS, ensure_ascii=False)};
const PLABELS = {json.dumps(PLAY_LABELS, ensure_ascii=False)};
const OUTLABELS = {json.dumps(OUT_LABELS, ensure_ascii=False)};
const teams = Array.from(new Set(SHOTS.map(s => s.team)));
const selTeam = document.getElementById('sel-team');
teams.forEach(t => {{
  const o = document.createElement('option');
  o.value = t; o.textContent = t;
  if (t.toLowerCase() === 'muñiz') o.selected = true;
  selTeam.appendChild(o);
}});
const pct = (n,d) => d>0 ? Math.round(n/d*1000)/10 : 0;
const fmt = v => v.toFixed(1).replace('.',',') + '%';
const col = (p,has) => !has ? 'var(--muted)' : p>=60 ? 'var(--ok)' : p>=35 ? 'var(--warn)' : 'var(--bad)';
const bg = (p,has) => !has ? 'transparent' : p>=60 ? 'rgba(34,197,94,.18)' : p>=35 ? 'rgba(245,158,11,.18)' : 'rgba(239,68,68,.16)';

function render() {{
  const team = selTeam.value;
  const verOnly = document.getElementById('sel-ver').value === 'ver';
  const seg = document.getElementById('sel-seg').value;
  const list = SHOTS.filter(s => s.team===team && (!verOnly || s.v) && (seg==='all' || String(s.seg)===seg));
  const total = list.length, g = list.filter(x=>x.out==='gol').length, a = list.filter(x=>x.out==='atajada').length, p = list.filter(x=>x.out==='palo').length, oth = total-g-a-p;
  document.getElementById('hm-title').textContent = 'Mapa del Arco 3×3 — ' + team + ' en ataque';
  document.getElementById('players-title').textContent = 'Jugadores de ' + team + ' — Tarjetas Individuales 3×3 (G/L por cuadrante)';
  document.getElementById('kpis').innerHTML = [
    ['Lanzamientos', total, 'var(--text)'], ['Goles', g, 'var(--ok)'], ['Atajadas', a, 'var(--save)'],
    ['Palos', p, 'var(--warn)'], ['Afuera/Bloq.', oth, 'var(--bad)'],
    ['% Efectividad', fmt(pct(g,total)), col(pct(g,total), total>0)],
    ['% A puerta', fmt(pct(g,g+a)), col(pct(g,g+a), (g+a)>0)]
  ].map(([l,v,c]) => `<div class="kpi"><small>${{l}}</small><strong style="color:${{c}}">${{v}}</strong></div>`).join('');

  const zmap = {{}}; for (let i=1;i<=9;i++) zmap[i]={{s:0,g:0,a:0,p:0}}; let noz=0;
  list.forEach(s => {{ if(s.z>=1 && s.z<=9){{ zmap[s.z].s++; if(s.out==='gol') zmap[s.z].g++; else if(s.out==='atajada') zmap[s.z].a++; else if(s.out==='palo') zmap[s.z].p++; }} else noz++; }});
  document.getElementById('goal-grid').innerHTML = [1,2,3,4,5,6,7,8,9].map(i => {{
    const c = zmap[i], gp = pct(c.g,c.s);
    return `<div class="zcell" style="background:${{bg(gp,c.s>0)}}"><div class="muted">Z${{i}} · ${{ZLABELS[i]}}</div><strong style="color:${{col(gp,c.s>0)}}">${{c.s?fmt(gp):'—'}}</strong><div>${{c.g}}G · ${{c.a}}A · ${{c.p}}P (${{c.s}})</div></div>`;
  }}).join('');
  document.getElementById('unassigned').textContent = noz ? `Sin cuadrante asignado: ${{noz}} lanzamiento(s).` : 'Todos los lanzamientos filtrados tienen cuadrante.';

  const barBlock = (label, g_, s_) => {{
    const pp = pct(g_, s_);
    return `<div style="margin-bottom:8px;"><div class="row" style="font-size:12px;"><span>${{label}}</span><strong style="color:${{col(pp,s_>0)}}">${{g_}}/${{s_}} (${{fmt(pp)}})</strong></div><div class="bar"><span style="width:${{pp}}%;background:${{col(pp,s_>0)}}"></span></div></div>`;
  }};
  document.getElementById('zones-bars').innerHTML = [
    ['Arriba (Z1–Z3)',[1,2,3]], ['Medio (Z4–Z6)',[4,5,6]], ['Abajo (Z7–Z9)',[7,8,9]]
  ].map(([lbl,zs]) => {{
    const sub = list.filter(x=>zs.includes(x.z));
    return barBlock(lbl, sub.filter(x=>x.out==='gol').length, sub.length);
  }}).join('');
  const omap = new Map();
  list.forEach(s => {{ if(!omap.has(s.orig)) omap.set(s.orig,{{s:0,g:0}}); const o=omap.get(s.orig); o.s++; if(s.out==='gol') o.g++; }});
  document.getElementById('origin-bars').innerHTML = Array.from(omap.entries()).sort((a,b)=>b[1].s-a[1].s).map(([k,v])=>barBlock(OLABELS[k]||k, v.g, v.s)).join('');

  const pmap = new Map();
  list.forEach(s => {{
    const k = s.p===null ? 'S/N' : String(s.p);
    if(!pmap.has(k)) pmap.set(k,{{k,num:s.p===null?999:s.p,name:s.name||'',s:0,g:0,a:0,p:0,o:0,z:Array.from({{length:10}},()=>({{s:0,g:0}}))}});
    const st = pmap.get(k); st.s++; if(s.out==='gol') st.g++; else if(s.out==='atajada') st.a++; else if(s.out==='palo') st.p++; else st.o++;
    if(s.z>=1 && s.z<=9){{ st.z[s.z].s++; if(s.out==='gol') st.z[s.z].g++; }}
  }});
  const players = Array.from(pmap.values()).sort((a,b)=>b.s-a.s||b.g-a.g||a.num-b.num);
  document.getElementById('player-cards').innerHTML = players.map(pl => {{
    const pp = pct(pl.g,pl.s);
    const gz = [1,2,3,4,5,6,7,8,9].filter(i=>pl.z[i].g>0).map(i=>`Z${{i}}:${{pl.z[i].g}}`).join(', ') || '—';
    return `<div class="pcard">
      <div class="row"><div><span class="badge">${{pl.k==='S/N'?'S/N':'#'+pl.k}}</span> <strong>${{pl.name||''}}</strong></div><strong style="font-size:18px;color:${{col(pp,pl.s>0)}}">${{fmt(pp)}}</strong></div>
      <div class="stats4"><div><b style="color:var(--ok)">${{pl.g}}</b><br/>G</div><div><b style="color:var(--save)">${{pl.a}}</b><br/>A</div><div><b style="color:var(--warn)">${{pl.p}}</b><br/>P</div><div><b style="color:var(--bad)">${{pl.o}}</b><br/>Af/Bq</div></div>
      <div class="mgoal">${{[1,2,3,4,5,6,7,8,9].map(i=>{{const c=pl.z[i];const zp=pct(c.g,c.s);return `<div class="mz" style="background:${{bg(zp,c.s>0)}};color:${{col(zp,c.s>0)}}">${{c.s?`${{c.g}}/${{c.s}}<div class="muted" style="font-size:10px">Z${{i}}</div>`:'·'}}</div>`;}}).join('')}}</div>
      <div class="muted">Convirtió en: <strong style="color:var(--text)">${{gz}}</strong></div>
    </div>`;
  }}).join('');
  document.getElementById('ptable').innerHTML = players.map(pl => {{
    const pp = pct(pl.g,pl.s), ot = pl.g+pl.a;
    const gz = [1,2,3,4,5,6,7,8,9].filter(i=>pl.z[i].g>0).map(i=>`Z${{i}}:${{pl.z[i].g}}`).join(', ') || '—';
    return `<tr><td><strong>${{pl.k==='S/N'?'S/N':'#'+pl.k}}</strong> ${{pl.name}}</td><td class="num">${{pl.s}}</td><td class="num">${{pl.g}}</td><td class="num">${{pl.a}}</td><td class="num">${{pl.p}}</td><td class="num">${{pl.o}}</td><td class="num" style="color:${{col(pp,pl.s>0)}}"><strong>${{fmt(pp)}}</strong></td><td class="num">${{ot?fmt(pct(pl.g,ot)):'—'}}</td><td>${{gz}}</td></tr>`;
  }}).join('');
  document.getElementById('log-n').textContent = list.length;
  document.getElementById('log').innerHTML = list.map(e => `<tr><td style="white-space:nowrap">${{e.seg}}T ${{e.mmss}}</td><td style="white-space:nowrap">${{e.p===null?'S/N':'#'+e.p}} ${{e.name}}</td><td>${{OLABELS[e.orig]||e.orig}}</td><td>${{PLABELS[e.play]||e.play}}</td><td>${{e.z?'Z'+e.z:'—'}}</td><td>${{OUTLABELS[e.out]||e.out}}</td><td>${{e.v?'Sí':'No'}}</td><td class="muted">${{e.note}}</td></tr>`).join('');
}}
['sel-team','sel-ver','sel-seg'].forEach(id => document.getElementById(id).addEventListener('change', render));
render();
</script>
</body>
</html>"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    HTML_DIR.mkdir(parents=True, exist_ok=True)

    player_dict = load_or_create_player_dict()
    matches, events = read_database()

    summary_rows = compute_match_summary(matches, events)
    muniz_rows = compute_player_rows(events, player_dict, only_target=True)
    rival_rows = compute_player_rows(events, player_dict, only_target=False)
    zone_rows = compute_zone_rows(events)
    orig_play_rows = compute_origin_play_rows(events)
    audit_rows = compute_audit_rows(events)

    event_rows: list[dict[str, Any]] = []
    for e in events:
        event_rows.append(
            {
                "id_evento": e["id"],
                "partido": e["match_title"] or f"Partido {e['match_id']}",
                "tiempo": e["segment_label"] or f"Seg {e['segment_number']}",
                "minuto": fmt_mmss(e["timestamp_start"]),
                "equipo": e["team_name"] or "Sin equipo",
                "dorsal": "S/N" if e["player_number"] is None else str(e["player_number"]),
                "nombre": resolve_player_name(player_dict, e["team_name"] or "", e["player_number"], e["match_title"]),
                "categoria": e["event_category"],
                "fase": e["phase"],
                "origen": ORIG_LABELS.get(e["shot_origin"] or "", e["shot_origin"] or ""),
                "jugada": PLAY_LABELS.get(e["play_type"] or "", e["play_type"] or ""),
                "cuadrante": f"Z{e['goal_zone']}" if e["goal_zone"] else "",
                "ubicacion_arco": ZONE_LABELS.get(e["goal_zone"], "") if e["goal_zone"] else "",
                "resultado": OUT_LABELS.get(e["outcome"] or "", e["outcome"] or ""),
                "confianza": e["confidence"],
                "verificado": "Sí" if e["verified_by_human"] else "No",
                "nota": e["ai_notes"] or "",
            }
        )

    # Headers
    h_summary = [
        ("id_partido", "ID"), ("fecha", "Fecha"), ("partido", "Partido"), ("rival", "Rival"),
        ("color_muniz", "Camiseta Muñiz"), ("color_rival", "Camiseta Rival"),
        ("goles_muniz", "Goles Muñiz"), ("goles_rival", "Goles Rival"), ("resultado", "Resultado"),
        ("lanz_muniz", "Lanz. Muñiz"), ("verif_muniz", "Verif. Muñiz"), ("pct_gol_muniz", "% Gol Muñiz"),
        ("lanz_rival", "Lanz. Rival"), ("verif_rival", "Verif. Rival"), ("pct_gol_rival", "% Gol Rival"),
        ("perdidas_muniz", "Pérd. Muñiz"), ("perdidas_rival", "Pérd. Rival"),
        ("sanciones_muniz", "Sanc. Muñiz"), ("sanciones_rival", "Sanc. Rival"),
        ("total_eventos", "Total Eventos"),
    ]
    h_players = [
        ("partido", "Partido"), ("equipo", "Equipo"), ("dorsal", "Dorsal"), ("nombre", "Nombre"),
        ("lanzamientos", "Lanz."), ("verificados", "Verif."), ("goles", "Goles"),
        ("atajadas", "Ataj."), ("palos", "Palos"), ("afuera", "Afuera"), ("bloq_falta", "Bloq/Falta"),
        ("pct_gol", "% Gol"), ("pct_a_puerta", "% A puerta"),
        ("zona_mas_tirada", "Zona + tirada"), ("goles_por_zona", "Goles por zona"),
        ("Z1", "Z1"), ("Z2", "Z2"), ("Z3", "Z3"), ("Z4", "Z4"), ("Z5", "Z5"),
        ("Z6", "Z6"), ("Z7", "Z7"), ("Z8", "Z8"), ("Z9", "Z9"), ("sin_zona", "Sin zona"),
    ]
    h_zones = [
        ("partido", "Partido"), ("perspectiva", "Perspectiva"), ("cuadrante", "Zona"),
        ("ubicacion", "Ubicación"), ("lanzamientos", "Lanz."), ("goles", "Goles"),
        ("atajadas", "Atajadas"), ("palos", "Palos"), ("afuera", "Afuera"),
        ("pct_gol", "% Gol"), ("pct_atajada", "% Atajada"),
    ]
    h_orig = [
        ("partido", "Partido"), ("equipo", "Equipo"), ("dimension", "Dimensión"),
        ("categoria", "Categoría"), ("lanzamientos", "Lanz."), ("goles", "Goles"),
        ("atajadas", "Atajadas"), ("palos", "Palos"), ("afuera_bloq", "Af./Bloq."), ("pct_gol", "% Gol"),
    ]
    h_events = [
        ("id_evento", "ID"), ("partido", "Partido"), ("tiempo", "Tiempo"), ("minuto", "Minuto"),
        ("equipo", "Equipo"), ("dorsal", "Dorsal"), ("nombre", "Nombre"),
        ("categoria", "Categoría"), ("fase", "Fase"), ("origen", "Origen"), ("jugada", "Jugada"),
        ("cuadrante", "Zona"), ("ubicacion_arco", "Ubicación Arco"), ("resultado", "Resultado"),
        ("confianza", "Confianza"), ("verificado", "Verificado"), ("nota", "Nota"),
    ]
    h_audit = [
        ("tipo", "Tipo de alerta"), ("partido", "Partido"), ("equipo", "Equipo"),
        ("id_evento", "ID"), ("momento", "Momento"), ("detalle", "Detalle"),
    ]

    # 1. Excel Workbook
    wb = Workbook()
    ws1 = wb.active
    ws1.title = "1_Resumen_Partidos"
    style_sheet(ws1, summary_rows, h_summary, {"pct_gol_muniz", "pct_gol_rival"}, "Base de Datos Histórica — Muñiz Handball (Resumen de Partidos)")

    ws2 = wb.create_sheet("2_Jugadores_Muniz")
    style_sheet(ws2, muniz_rows, h_players, {"pct_gol", "pct_a_puerta"}, "Lanzadores de Muñiz por Partido (Z1–Z9 en formato Goles/Lanzamientos)")

    ws3 = wb.create_sheet("3_Rivales_vs_Muniz")
    style_sheet(ws3, rival_rows, h_players, {"pct_gol", "pct_a_puerta"}, "Scouting de Rivales vs Muñiz (Z1–Z9 en formato Goles/Lanzamientos)")

    ws4 = wb.create_sheet("4_Cuadrantes_3x3")
    style_sheet(ws4, zone_rows, h_zones, {"pct_gol", "pct_atajada"}, "Efectividad por Cuadrante del Arco 3×3 (Vista frontal del lanzador)")

    ws5 = wb.create_sheet("5_Origen_y_Jugadas")
    style_sheet(ws5, orig_play_rows, h_orig, {"pct_gol"}, "Efectividad por Origen de Lanzamiento y Tipo de Jugada")

    ws6 = wb.create_sheet("6_Eventos_Detalle")
    style_sheet(ws6, event_rows, h_events, set(), "Registro Completo de Eventos (listo para tablas dinámicas / Google Sheets)")

    ws7 = wb.create_sheet("7_Alertas_Auditoria")
    style_sheet(ws7, audit_rows, h_audit, set(), "Auditoría Automática — Sin verificar, S/N, Sin zona y Posibles discrepancias")

    wb.save(EXCEL_PATH)

    # 2. CSVs (UTF-8 BOM)
    write_csv(CSV_DIR / "partidos.csv", summary_rows, h_summary)
    write_csv(CSV_DIR / "jugadores_muniz.csv", muniz_rows, h_players)
    write_csv(CSV_DIR / "rivales_vs_muniz.csv", rival_rows, h_players)
    write_csv(CSV_DIR / "eventos.csv", event_rows, h_events)

    # 3. Portable JSON
    payload = {
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "equipo_objetivo": TARGET_TEAM,
        "fuente_db": "storage/handball.db",
        "resumen_partidos": summary_rows,
        "jugadores_muniz": muniz_rows,
        "rivales_vs_muniz": rival_rows,
        "cuadrantes_3x3": zone_rows,
        "origen_y_jugadas": orig_play_rows,
        "eventos": event_rows,
        "alertas_auditoria": audit_rows,
    }
    JSON_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Offline shareable HTML dashboard per match
    generated_htmls: list[Path] = []
    for m in matches:
        mevs = [e for e in events if e["match_id"] == m["id"]]
        if not mevs:
            continue
        out_html = HTML_DIR / f"Dashboard_{safe_filename(m['title'])}.html"
        out_html.write_text(build_offline_dashboard_html(m, mevs, player_dict), encoding="utf-8")
        generated_htmls.append(out_html)

    print("OK - Base de datos exportada en:", OUT_DIR)
    print(f"  Partidos: {len(summary_rows)} | Eventos totales: {len(event_rows)} | Alertas: {len(audit_rows)}")
    print(f"  Excel: {EXCEL_PATH}")
    print(f"  JSON:  {JSON_PATH}")
    print(f"  CSVs:  {CSV_DIR}")
    for h in generated_htmls:
        print(f"  HTML:  {h}")


if __name__ == "__main__":
    main()
