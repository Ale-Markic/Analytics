import React, { useCallback, useEffect, useState } from 'react';
import { BarChart3, CheckCircle2, Filter, Loader2, Play, RotateCcw, Sparkles } from 'lucide-react';
import { api } from '../api/client';
import { ClipPlayer } from '../components/tactical/ClipPlayer';
import { GoalHeatmap3x3 } from '../components/tactical/GoalHeatmap3x3';
import { PlayFrequencyChart } from '../components/tactical/PlayFrequencyChart';
import { ShotEfficiencyChart } from '../components/tactical/ShotEfficiencyChart';
import {
  GOAL_ZONE_LABELS,
  OUTCOME_LABELS,
  PLAY_TYPE_LABELS,
  SHOT_ORIGIN_LABELS,
  resolveJerseySwatch,
  type AppView,
  type EventOutcome,
  type Match,
  type MatchEvent,
  type PlayType,
  type ShotOrigin,
  type TacticalDashboard,
} from '../types/domain';

interface TacticalDashboardViewProps {
  match: Match | null;
  onNavigate: (view: AppView) => void;
}

export const TacticalDashboardView: React.FC<TacticalDashboardViewProps> = ({
  match,
  onNavigate,
}) => {
  const [teamId, setTeamId] = useState<number | null>(null);
  const [playType, setPlayType] = useState<string>('');
  const [shotOrigin, setShotOrigin] = useState<string>('');
  const [outcome, setOutcome] = useState<string>('');
  const [selectedGoalZone, setSelectedGoalZone] = useState<number | null>(null);

  const [dashboard, setDashboard] = useState<TacticalDashboard | null>(null);
  const [filteredEvents, setFilteredEvents] = useState<MatchEvent[]>([]);
  const [selectedEventId, setSelectedEventId] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);

  // Reset filters on match change
  useEffect(() => {
    setTeamId(null);
    setPlayType('');
    setShotOrigin('');
    setOutcome('');
    setSelectedGoalZone(null);
  }, [match?.id]);

  const fetchDashboard = useCallback(async () => {
    if (!match) return;
    setLoading(true);
    try {
      const [dash, events] = await Promise.all([
        api.getTacticalDashboard(match.id, {
          team_id: teamId,
          play_type: playType || null,
          shot_origin: shotOrigin || null,
          outcome: outcome || null,
        }),
        api.listEvents({
          match_id: match.id,
          team_id: teamId,
          play_type: playType || null,
          shot_origin: shotOrigin || null,
          outcome: outcome || null,
          goal_zone: selectedGoalZone,
        }),
      ]);
      setDashboard(dash);
      setFilteredEvents(events);
      setSelectedEventId((prev) =>
        prev && events.some((e) => e.id === prev) ? prev : (events[0]?.id ?? null),
      );
    } finally {
      setLoading(false);
    }
  }, [match, teamId, playType, shotOrigin, outcome, selectedGoalZone]);

  useEffect(() => {
    fetchDashboard();
  }, [fetchDashboard]);

  if (!match) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center">
        <BarChart3 className="h-10 w-10 text-slate-600 mx-auto mb-3" />
        <h2 className="text-base font-bold text-slate-200">Sin partido seleccionado</h2>
        <button
          type="button"
          onClick={() => onNavigate('library')}
          className="mt-4 px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 font-bold text-xs"
        >
          Ir a Biblioteca
        </button>
      </div>
    );
  }

  if (match.event_count === 0) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center">
        <Sparkles className="h-10 w-10 text-emerald-400 mx-auto mb-3" />
        <h2 className="text-base font-bold text-slate-100">
          Todavía no hay eventos importados para "{match.title}"
        </h2>
        <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
          Andá a la Estación de Análisis para enviar un segmento a Gemini (o cargar un JSON de
          prueba) e importar las jugadas.
        </p>
        <button
          type="button"
          onClick={() => onNavigate('analysis')}
          className="mt-4 px-5 py-2.5 rounded-xl bg-emerald-500 text-slate-950 font-bold text-xs"
        >
          Ir a Estación de Análisis
        </button>
      </div>
    );
  }

  const selectedEvent = filteredEvents.find((e) => e.id === selectedEventId) ?? null;
  const hasFilters = Boolean(teamId || playType || shotOrigin || outcome || selectedGoalZone);

  const resetFilters = () => {
    setTeamId(null);
    setPlayType('');
    setShotOrigin('');
    setOutcome('');
    setSelectedGoalZone(null);
  };

  return (
    <div className="flex flex-col gap-6">
      {/* Filter Bar */}
      <section className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center gap-3">
        <div className="flex items-center gap-2 text-xs font-bold text-slate-300 mr-1">
          <Filter className="h-4 w-4 text-emerald-400" />
          Filtros:
        </div>

        <select
          aria-label="Filtrar por equipo"
          value={teamId ?? ''}
          onChange={(e) => setTeamId(e.target.value ? Number(e.target.value) : null)}
          className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
        >
          <option value="">Todos los equipos</option>
          {match.teams.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name} ({t.side === 'home' ? 'Local' : 'Visitante'})
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrar por tipo de jugada"
          value={playType}
          onChange={(e) => setPlayType(e.target.value)}
          className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
        >
          <option value="">Todas las jugadas</option>
          {(Object.keys(PLAY_TYPE_LABELS) as PlayType[]).map((key) => (
            <option key={key} value={key}>
              {PLAY_TYPE_LABELS[key]}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrar por zona de lanzamiento"
          value={shotOrigin}
          onChange={(e) => setShotOrigin(e.target.value)}
          className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
        >
          <option value="">Todas las zonas</option>
          {(Object.keys(SHOT_ORIGIN_LABELS) as ShotOrigin[]).map((key) => (
            <option key={key} value={key}>
              {SHOT_ORIGIN_LABELS[key]}
            </option>
          ))}
        </select>

        <select
          aria-label="Filtrar por resultado"
          value={outcome}
          onChange={(e) => setOutcome(e.target.value)}
          className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
        >
          <option value="">Todos los resultados</option>
          {(Object.keys(OUTCOME_LABELS) as EventOutcome[]).map((key) => (
            <option key={key} value={key}>
              {OUTCOME_LABELS[key]}
            </option>
          ))}
        </select>

        {selectedGoalZone !== null && (
          <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 text-xs font-semibold">
            Cuadrante #{selectedGoalZone} ({GOAL_ZONE_LABELS[selectedGoalZone]})
          </span>
        )}

        {hasFilters && (
          <button
            type="button"
            onClick={resetFilters}
            className="ml-auto inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-200 transition"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            Limpiar filtros
          </button>
        )}
      </section>

      {/* KPI Strip */}
      {dashboard && (
        <section className="grid grid-cols-2 sm:grid-cols-5 gap-3">
          {[
            { label: 'Lanzamientos', value: dashboard.summary.total_shots, accent: 'text-slate-100' },
            { label: 'Goles', value: dashboard.summary.total_goals, accent: 'text-emerald-400' },
            { label: 'Atajadas', value: dashboard.summary.total_saves, accent: 'text-sky-400' },
            {
              label: 'Efectividad',
              value: `${dashboard.summary.shot_efficiency_pct}%`,
              accent: 'text-amber-300',
            },
            {
              label: 'Validados',
              value: `${dashboard.summary.verified_events}/${dashboard.summary.total_events}`,
              accent: 'text-indigo-300',
            },
          ].map((kpi) => (
            <div
              key={kpi.label}
              className="bg-slate-900/90 border border-slate-800 rounded-2xl px-4 py-3.5"
            >
              <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                {kpi.label}
              </p>
              <p className={`text-2xl font-extrabold font-mono mt-1 ${kpi.accent}`}>{kpi.value}</p>
            </div>
          ))}
        </section>
      )}

      {/* Main Tactical Grid: Heatmap + Integrated Clip Player & Playlist */}
      {loading && !dashboard ? (
        <div className="py-16 flex items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
          Calculando métricas tácticas...
        </div>
      ) : (
        dashboard && (
          <>
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
              <div className="xl:col-span-5">
                <GoalHeatmap3x3
                  heatmap={dashboard.goalkeeper_heatmap}
                  selectedZone={selectedGoalZone}
                  onSelectZone={setSelectedGoalZone}
                />
              </div>

              <div className="xl:col-span-7 grid grid-cols-1 lg:grid-cols-12 gap-4">
                <div className="lg:col-span-7">
                  <ClipPlayer event={selectedEvent} loop autoPlay={false} />
                </div>

                {/* Filtered Clips List */}
                <div className="lg:col-span-5 bg-slate-900/90 border border-slate-800 rounded-2xl p-4 flex flex-col max-h-[440px]">
                  <div className="flex items-center justify-between pb-3 border-b border-slate-800">
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                      Clips Filtrados ({filteredEvents.length})
                    </h3>
                    {selectedGoalZone !== null && (
                      <span className="text-[11px] font-mono text-emerald-300">
                        Zona #{selectedGoalZone}
                      </span>
                    )}
                  </div>

                  <div className="flex-1 overflow-y-auto mt-2.5 space-y-1.5 pr-1">
                    {filteredEvents.length === 0 ? (
                      <p className="text-xs text-slate-500 text-center py-8">
                        Sin clips para esta combinación de filtros.
                      </p>
                    ) : (
                      filteredEvents.map((ev) => {
                        const active = ev.id === selectedEventId;
                        return (
                          <button
                            key={ev.id}
                            type="button"
                            onClick={() => setSelectedEventId(ev.id)}
                            className={`w-full text-left rounded-xl px-3 py-2.5 border transition flex items-center justify-between gap-2 ${
                              active
                                ? 'bg-emerald-500/15 border-emerald-500/50'
                                : 'bg-slate-950/60 border-slate-800/80 hover:border-slate-700'
                            }`}
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-1.5">
                                <span
                                  className="w-2.5 h-2.5 rounded-full shrink-0"
                                  style={{ backgroundColor: resolveJerseySwatch(ev.team_color) }}
                                />
                                <span className="text-xs font-mono font-bold text-slate-200">
                                  {ev.timestamp_mmss}
                                </span>
                                <span className="text-xs font-semibold text-slate-100 truncate">
                                  {ev.play_type ? PLAY_TYPE_LABELS[ev.play_type] : ev.event_category}
                                </span>
                              </div>
                              <div className="flex items-center gap-2 text-[11px] text-slate-400 mt-0.5">
                                <span>{ev.outcome ? OUTCOME_LABELS[ev.outcome] : '—'}</span>
                                {ev.goal_zone != null && (
                                  <span className="font-mono text-indigo-300">Z#{ev.goal_zone}</span>
                                )}
                                {ev.verified_by_human && (
                                  <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                                )}
                              </div>
                            </div>
                            <Play
                              className={`h-3.5 w-3.5 shrink-0 ${
                                active ? 'text-emerald-300' : 'text-slate-500'
                              }`}
                            />
                          </button>
                        );
                      })
                    )}
                  </div>
                </div>
              </div>
            </div>

            {/* Bottom Charts Row */}
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              <PlayFrequencyChart data={dashboard.play_frequency} />
              <ShotEfficiencyChart data={dashboard.shot_efficiency} />
            </div>
          </>
        )
      )}
    </div>
  );
};
