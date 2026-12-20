import React, { useCallback, useEffect, useState } from 'react';
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Keyboard,
  Loader2,
  Sparkles,
  Trash2,
} from 'lucide-react';
import { api } from '../api/client';
import { ClipPlayer } from '../components/tactical/ClipPlayer';
import { GoalZonePicker3x3 } from '../components/tactical/GoalZonePicker3x3';
import {
  PLAY_TYPE_LABELS,
  type AppView,
  type EventOutcome,
  type Match,
  type MatchEvent,
  type PlayType,
} from '../types/domain';
import type { ToastItem } from '../components/layout/AppShell';

interface ValidationQueueViewProps {
  match: Match | null;
  onRefreshMatches: () => Promise<void>;
  onNavigate: (view: AppView) => void;
  onToast: (toast: Omit<ToastItem, 'id'>) => void;
}

const QUICK_OUTCOMES: { value: EventOutcome; label: string; shortcut: string; activeCls: string }[] = [
  {
    value: 'gol',
    label: 'Gol',
    shortcut: 'G',
    activeCls: 'bg-emerald-500/25 border-emerald-400 text-emerald-200 ring-2 ring-emerald-400/30',
  },
  {
    value: 'atajada',
    label: 'Atajada',
    shortcut: 'A',
    activeCls: 'bg-sky-500/25 border-sky-400 text-sky-200 ring-2 ring-sky-400/30',
  },
  {
    value: 'palo',
    label: 'Palo',
    shortcut: 'P',
    activeCls: 'bg-amber-500/25 border-amber-400 text-amber-200 ring-2 ring-amber-400/30',
  },
  {
    value: 'afuera',
    label: 'Afuera',
    shortcut: 'F',
    activeCls: 'bg-rose-500/25 border-rose-400 text-rose-200 ring-2 ring-rose-400/30',
  },
];

export const ValidationQueueView: React.FC<ValidationQueueViewProps> = ({
  match,
  onRefreshMatches,
  onNavigate,
  onToast,
}) => {
  const [onlyLowConfidence, setOnlyLowConfidence] = useState(true);
  const [events, setEvents] = useState<MatchEvent[]>([]);
  const [currentIdx, setCurrentIdx] = useState(0);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  // Draft edits for current event
  const [draftZone, setDraftZone] = useState<number | null>(null);
  const [draftOutcome, setDraftOutcome] = useState<EventOutcome | null>(null);
  const [draftPlayType, setDraftPlayType] = useState<PlayType | ''>('');
  const [draftPlayerNum, setDraftPlayerNum] = useState<string>('');

  const loadQueue = useCallback(async () => {
    if (!match) {
      setEvents([]);
      return;
    }
    setLoading(true);
    try {
      const list = await api.listEvents({
        match_id: match.id,
        only_low_confidence: onlyLowConfidence,
      });
      setEvents(list);
      setCurrentIdx((prev) => (list.length === 0 ? 0 : Math.min(prev, list.length - 1)));
    } finally {
      setLoading(false);
    }
  }, [match, onlyLowConfidence]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const currentEvent = events[currentIdx] ?? null;

  useEffect(() => {
    if (!currentEvent) return;
    setDraftZone(currentEvent.goal_zone);
    setDraftOutcome(currentEvent.outcome);
    setDraftPlayType(currentEvent.play_type ?? '');
    setDraftPlayerNum(currentEvent.player_number != null ? String(currentEvent.player_number) : '');
  }, [currentEvent?.id]);

  const handleConfirmAndNext = useCallback(async () => {
    if (!currentEvent || saving) return;
    setSaving(true);
    try {
      const parsedNum = draftPlayerNum.trim() ? Number(draftPlayerNum) : null;
      await api.updateEvent(currentEvent.id, {
        goal_zone: draftZone,
        clear_goal_zone: draftZone === null,
        outcome: draftOutcome,
        clear_outcome: draftOutcome === null,
        play_type: draftPlayType || null,
        player_number: parsedNum !== null && !Number.isNaN(parsedNum) ? parsedNum : null,
        confidence: 'high',
        verified_by_human: true,
      });

      if (onlyLowConfidence) {
        const remaining = events.filter((e) => e.id !== currentEvent.id);
        setEvents(remaining);
        setCurrentIdx((prev) => Math.min(prev, Math.max(0, remaining.length - 1)));
      } else {
        setEvents((prev) =>
          prev.map((e) =>
            e.id === currentEvent.id
              ? {
                  ...e,
                  goal_zone: draftZone,
                  outcome: draftOutcome,
                  play_type: draftPlayType || null,
                  confidence: 'high',
                  verified_by_human: true,
                }
              : e,
          ),
        );
        setCurrentIdx((prev) => (prev + 1 < events.length ? prev + 1 : prev));
      }
      await onRefreshMatches();
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'No se pudo guardar la validación',
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setSaving(false);
    }
  }, [
    currentEvent,
    saving,
    draftZone,
    draftOutcome,
    draftPlayType,
    draftPlayerNum,
    onlyLowConfidence,
    events,
    onRefreshMatches,
    onToast,
  ]);

  const handleDeleteCurrent = async () => {
    if (!currentEvent) return;
    try {
      await api.deleteEvent(currentEvent.id);
      const remaining = events.filter((e) => e.id !== currentEvent.id);
      setEvents(remaining);
      setCurrentIdx((prev) => Math.min(prev, Math.max(0, remaining.length - 1)));
      await onRefreshMatches();
      onToast({ tone: 'info', title: 'Evento descartado de la cola' });
    } catch {
      onToast({ tone: 'error', title: 'Error eliminando evento' });
    }
  };

  // Keyboard shortcuts: 1-9, G/A/P/F, Enter, Left/Right
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (!currentEvent) return;
      const target = e.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT')
      ) {
        return;
      }

      if (e.key >= '1' && e.key <= '9') {
        e.preventDefault();
        setDraftZone(Number(e.key));
        return;
      }
      const lower = e.key.toLowerCase();
      if (lower === 'g') {
        e.preventDefault();
        setDraftOutcome('gol');
      } else if (lower === 'a') {
        e.preventDefault();
        setDraftOutcome('atajada');
      } else if (lower === 'p') {
        e.preventDefault();
        setDraftOutcome('palo');
      } else if (lower === 'f') {
        e.preventDefault();
        setDraftOutcome('afuera');
      } else if (e.key === 'Enter') {
        e.preventDefault();
        void handleConfirmAndNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        setCurrentIdx((prev) => Math.max(0, prev - 1));
      } else if (e.key === 'ArrowRight') {
        e.preventDefault();
        setCurrentIdx((prev) => Math.min(events.length - 1, prev + 1));
      }
    };

    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [currentEvent, events.length, handleConfirmAndNext]);

  if (!match) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center">
        <CheckCircle2 className="h-10 w-10 text-slate-600 mx-auto mb-3" />
        <h2 className="text-base font-bold text-slate-200">Seleccioná un partido primero</h2>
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

  return (
    <div className="flex flex-col gap-5">
      {/* Top Control Strip */}
      <section className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <h2 className="text-base font-bold text-slate-50">Cola de Validación Rápida</h2>
          <span className="px-2.5 py-0.5 rounded-full text-xs font-mono bg-slate-950 border border-slate-800 text-slate-300">
            {events.length > 0 ? `${currentIdx + 1} / ${events.length}` : '0 pendientes'}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <label className="inline-flex items-center gap-2 cursor-pointer text-xs font-semibold text-slate-200 bg-slate-950 border border-slate-800 px-3 py-2 rounded-xl">
            <input
              type="checkbox"
              checked={onlyLowConfidence}
              onChange={(e) => {
                setOnlyLowConfidence(e.target.checked);
                setCurrentIdx(0);
              }}
              className="accent-emerald-500"
            />
            Solo confianza baja (dudosos)
          </label>

          <div className="flex items-center gap-1">
            <button
              type="button"
              disabled={currentIdx <= 0}
              onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
              className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-slate-300 hover:border-slate-600 disabled:opacity-30"
              aria-label="Evento anterior"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              type="button"
              disabled={currentIdx >= events.length - 1}
              onClick={() => setCurrentIdx((i) => Math.min(events.length - 1, i + 1))}
              className="p-2 rounded-xl bg-slate-950 border border-slate-800 text-slate-300 hover:border-slate-600 disabled:opacity-30"
              aria-label="Evento siguiente"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </section>

      {loading ? (
        <div className="py-16 flex items-center justify-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-5 w-5 animate-spin text-emerald-400" />
          Cargando cola de validación...
        </div>
      ) : !currentEvent ? (
        <div className="bg-slate-900/80 border border-emerald-500/30 rounded-2xl p-12 text-center">
          <CheckCircle2 className="h-12 w-12 text-emerald-400 mx-auto mb-3" />
          <h3 className="text-lg font-bold text-slate-100">
            {onlyLowConfidence
              ? '¡Cola de baja confianza al día!'
              : 'No hay eventos para revisar en este partido'}
          </h3>
          <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
            {onlyLowConfidence
              ? 'Todos los eventos dudosos fueron validados. Podés desactivar el filtro para revisar cualquier jugada o ir directo al Dashboard Táctico.'
              : 'Importá al menos un segmento desde la Estación de Análisis.'}
          </p>
          <div className="mt-5 flex items-center justify-center gap-3">
            {onlyLowConfidence && match.event_count > 0 && (
              <button
                type="button"
                onClick={() => setOnlyLowConfidence(false)}
                className="px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-100"
              >
                Ver todos los eventos ({match.event_count})
              </button>
            )}
            <button
              type="button"
              onClick={() => onNavigate(match.event_count > 0 ? 'dashboard' : 'analysis')}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 font-bold text-xs"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {match.event_count > 0 ? 'Ir al Dashboard Táctico' : 'Ir a Estación de Análisis'}
            </button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Looping 5s Clip */}
          <div className="lg:col-span-7 flex flex-col gap-3">
            <ClipPlayer event={currentEvent} loop autoPlay />

            {/* Keyboard Shortcuts Legend */}
            <div className="bg-slate-900/70 border border-slate-800 rounded-xl px-4 py-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-slate-400">
              <span className="inline-flex items-center gap-1.5 font-semibold text-slate-200">
                <Keyboard className="h-3.5 w-3.5 text-emerald-400" />
                Atajos:
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">
                  1–9
                </kbd>{' '}
                Cuadrante
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">G</kbd>{' '}
                Gol
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">A</kbd>{' '}
                Atajada
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">P</kbd>{' '}
                Palo
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">F</kbd>{' '}
                Afuera
              </span>
              <span>
                <kbd className="px-1.5 py-0.5 rounded bg-slate-800 text-slate-200 font-mono">
                  Enter
                </kbd>{' '}
                Confirmar y siguiente
              </span>
            </div>
          </div>

          {/* Right: 1-Click Validation Controls */}
          <div className="lg:col-span-5 bg-slate-900/90 border border-slate-800 rounded-2xl p-5 flex flex-col gap-5">
            <GoalZonePicker3x3 value={draftZone} onChange={setDraftZone} />

            {/* Outcome Quick Buttons */}
            <div className="flex flex-col gap-2">
              <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                Resultado del Lanzamiento
              </span>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                {QUICK_OUTCOMES.map((item) => {
                  const active = draftOutcome === item.value;
                  return (
                    <button
                      key={item.value}
                      type="button"
                      onClick={() => setDraftOutcome(item.value)}
                      className={`py-2.5 px-2 rounded-xl border text-xs font-bold transition flex flex-col items-center gap-0.5 ${
                        active
                          ? item.activeCls
                          : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-600'
                      }`}
                    >
                      <span>{item.label}</span>
                      <span className="text-[10px] font-mono opacity-75">[{item.shortcut}]</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Optional quick metadata adjustment */}
            <div className="grid grid-cols-3 gap-3">
              <div className="col-span-2 flex flex-col gap-1">
                <label className="text-[11px] font-semibold text-slate-400">Tipo de jugada</label>
                <select
                  value={draftPlayType}
                  onChange={(e) => setDraftPlayType(e.target.value as PlayType | '')}
                  className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
                >
                  <option value="">Sin especificar</option>
                  {(Object.keys(PLAY_TYPE_LABELS) as PlayType[]).map((key) => (
                    <option key={key} value={key}>
                      {PLAY_TYPE_LABELS[key]}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1">
                <label className="text-[11px] font-semibold text-slate-400">Dorsal #</label>
                <input
                  type="number"
                  min={0}
                  max={99}
                  value={draftPlayerNum}
                  onChange={(e) => setDraftPlayerNum(e.target.value)}
                  placeholder="--"
                  className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-xs font-mono text-slate-100 focus:outline-none focus:border-emerald-500"
                />
              </div>
            </div>

            {/* Primary Confirm & Discard */}
            <div className="flex items-center gap-2.5 pt-2 border-t border-slate-800">
              <button
                type="button"
                disabled={saving}
                onClick={handleConfirmAndNext}
                className="flex-1 py-3.5 px-4 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-extrabold text-sm transition flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20"
              >
                {saving ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <CheckCircle2 className="h-4 w-4 stroke-[2.5]" />
                )}
                Confirmar y Siguiente (Enter)
              </button>
              <button
                type="button"
                onClick={handleDeleteCurrent}
                title="Descartar falso positivo"
                className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 text-slate-400 hover:text-rose-400 hover:border-rose-500/40 transition"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
