from __future__ import annotations

from enum import Enum


class MatchSource(str, Enum):
    YOUTUBE = "youtube"
    DRIVE = "drive"
    UPLOAD = "upload"


class MatchStatus(str, Enum):
    PENDING = "pending"
    DOWNLOADING = "downloading"
    SEGMENTING = "segmenting"
    READY = "ready"
    ERROR = "error"


class SegmentMode(str, Enum):
    HALVES = "halves"
    MIN_15 = "15min"
    MIN_30 = "30min"


class TeamSide(str, Enum):
    HOME = "home"
    AWAY = "away"


class SegmentStatus(str, Enum):
    PENDING_ANALYSIS = "pending_analysis"
    IMPORTED = "imported"


class GamePhase(str, Enum):
    ATAQUE_POSICIONAL = "ataque_posicional"
    CONTRAATAQUE = "contraataque"
    REPLIEGUE = "repliegue"
    DEFENSA = "defensa"


class EventCategory(str, Enum):
    LANZAMIENTO = "lanzamiento"
    PERDIDA = "perdida"
    SANCION = "sancion"
    RECUPERACION = "recuperacion"
    CAMBIO = "cambio"
    JUGADA_TACTICA = "jugada_tactica"


class PlayType(str, Enum):
    CRUCE = "cruce"
    PIVOTE = "pivote"
    EXTREMO_IZQ = "extremo_izq"
    EXTREMO_DER = "extremo_der"
    LANZAMIENTO_EXTERIOR_9M = "lanzamiento_exterior_9m"
    PENETRACION_1V1 = "penetracion_1v1"
    CONTRAATAQUE_DIRECTO = "contraataque_directo"
    CONTRAATAQUE_SEGUNDA_OLEADA = "contraataque_segunda_oleada"
    SIETE_METROS = "7_metros"
    ARCO_VACIO = "arco_vacio"
    OTRO = "otro"


class ShotOrigin(str, Enum):
    M6_IZQ = "6m_izq"
    M6_CENTRO = "6m_centro"
    M6_DER = "6m_der"
    M9_IZQ = "9m_izq"
    M9_CENTRO = "9m_centro"
    M9_DER = "9m_der"
    EXTREMO_IZQ = "extremo_izq"
    EXTREMO_DER = "extremo_der"
    M7 = "7m"
    CAMPO_PROPIO = "campo_propio"


class EventOutcome(str, Enum):
    GOL = "gol"
    ATAJADA = "atajada"
    PALO = "palo"
    AFUERA = "afuera"
    FALTA = "falta"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


GOAL_ZONE_LABELS: dict[int, str] = {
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

PLAY_TYPE_LABELS: dict[str, str] = {
    PlayType.CRUCE.value: "Cruce",
    PlayType.PIVOTE.value: "Pivote",
    PlayType.EXTREMO_IZQ.value: "Extremo Izq.",
    PlayType.EXTREMO_DER.value: "Extremo Der.",
    PlayType.LANZAMIENTO_EXTERIOR_9M.value: "Lanzamiento 9m",
    PlayType.PENETRACION_1V1.value: "Penetración 1v1",
    PlayType.CONTRAATAQUE_DIRECTO.value: "Contraataque directo",
    PlayType.CONTRAATAQUE_SEGUNDA_OLEADA.value: "2.ª oleada",
    PlayType.SIETE_METROS.value: "7 metros",
    PlayType.ARCO_VACIO.value: "Arco vacío",
    PlayType.OTRO.value: "Otro",
}

SHOT_ORIGIN_LABELS: dict[str, str] = {
    ShotOrigin.M6_IZQ.value: "6m Izquierda",
    ShotOrigin.M6_CENTRO.value: "6m Centro",
    ShotOrigin.M6_DER.value: "6m Derecha",
    ShotOrigin.M9_IZQ.value: "9m Izquierda",
    ShotOrigin.M9_CENTRO.value: "9m Centro",
    ShotOrigin.M9_DER.value: "9m Derecha",
    ShotOrigin.EXTREMO_IZQ.value: "Extremo Izq.",
    ShotOrigin.EXTREMO_DER.value: "Extremo Der.",
    ShotOrigin.M7.value: "7 metros",
    ShotOrigin.CAMPO_PROPIO.value: "Campo propio",
}
