import React from 'react';
import {
  Activity,
  BarChart3,
  CheckCircle2,
  FileVideo,
  Info,
  Sparkles,
  AlertTriangle,
  X,
} from 'lucide-react';
import type { AppView, Match } from '../../types/domain';
import { resolveJerseySwatch } from '../../types/domain';

export interface ToastItem {
  id: string;
  tone: 'success' | 'info' | 'warning' | 'error';
  title: string;
  description?: string;
}

interface AppShellProps {
  activeView: AppView;
  onChangeView: (view: AppView) => void;
  matches: Match[];
  selectedMatchId: number | null;
  onSelectMatch: (matchId: number) => void;
  toasts: ToastItem[];
  onDismissToast: (id: string) => void;
  children: React.ReactNode;
}

const NAV_ITEMS: {
  id: AppView;
  label: string;
  shortDesc: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  {
    id: 'library',
    label: 'Biblioteca',
    shortDesc: 'Subir .mp4 / YouTube / Drive',
    icon: FileVideo,
  },
  {
    id: 'analysis',
    label: 'Puente Gemini',
    shortDesc: 'Segmentos, Prompt y JSON',
    icon: Sparkles,
  },
  {
    id: 'dashboard',
    label: 'Dashboard Táctico',
    shortDesc: 'Mapa 3x3, Jugadas y Clips',
    icon: BarChart3,
  },
  {
    id: 'validation',
    label: 'Cola de Validación',
    shortDesc: 'Revisión en 1 clic',
    icon: CheckCircle2,
  },
];

export const AppShell: React.FC<AppShellProps> = ({
  activeView,
  onChangeView,
  matches,
  selectedMatchId,
  onSelectMatch,
  toasts,
  onDismissToast,
  children,
}) => {
  const activeMatch = matches.find((m) => m.id === selectedMatchId) ?? null;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="max-w-[1600px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-600 flex items-center justify-center shadow-lg shadow-emerald-500/20 shrink-0">
              <Activity className="h-5 w-5 text-slate-950 stroke-[2.4]" />
            </div>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base font-bold tracking-tight text-slate-50 truncate">
                Handball Tactical Studio
              </h1>
              <p className="text-[11px] text-slate-400 truncate">
                Análisis de video local · Modo Sin API (Puente Gemini)
              </p>
            </div>
          </div>

          {/* Nav Pills */}
          <nav className="hidden lg:flex items-center gap-1 bg-slate-900/90 p-1 rounded-xl border border-slate-800">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeView === item.id;
              const badgeCount =
                item.id === 'validation' && activeMatch && activeMatch.low_confidence_count > 0
                  ? activeMatch.low_confidence_count
                  : null;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onChangeView(item.id)}
                  className={`flex items-center gap-2 px-3.5 py-2 rounded-lg text-xs font-semibold transition-all ${
                    active
                      ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 shadow-sm'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/70 border border-transparent'
                  }`}
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                  {badgeCount !== null && (
                    <span className="px-1.5 py-0.5 text-[10px] rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono">
                      {badgeCount}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>

          {/* Active Match Selector */}
          <div className="flex items-center gap-2.5 min-w-0">
            {matches.length > 0 ? (
              <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 rounded-xl px-3 py-1.5">
                {activeMatch && activeMatch.teams.length === 2 && (
                  <div className="hidden sm:flex items-center -space-x-1">
                    {activeMatch.teams.map((t) => (
                      <span
                        key={t.id}
                        title={`${t.name} (${t.jersey_color})`}
                        className="w-3.5 h-3.5 rounded-full border border-slate-950"
                        style={{ backgroundColor: resolveJerseySwatch(t.jersey_color) }}
                      />
                    ))}
                  </div>
                )}
                <select
                  aria-label="Partido activo"
                  value={selectedMatchId ?? ''}
                  onChange={(e) => onSelectMatch(Number(e.target.value))}
                  className="bg-transparent text-xs sm:text-sm font-medium text-slate-100 focus:outline-none max-w-[180px] sm:max-w-[260px] truncate cursor-pointer"
                >
                  {matches.map((m) => (
                    <option key={m.id} value={m.id} className="bg-slate-900 text-slate-100">
                      {m.title} ({m.event_count} ev.)
                    </option>
                  ))}
                </select>
              </div>
            ) : (
              <span className="text-xs text-slate-500 px-3 py-1.5 rounded-xl border border-slate-800 bg-slate-900/50">
                Sin partidos cargados
              </span>
            )}
          </div>
        </div>

        {/* Mobile Nav */}
        <div className="lg:hidden border-t border-slate-800/80 px-3 py-2 flex items-center gap-1 overflow-x-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeView === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onChangeView(item.id)}
                className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold whitespace-nowrap ${
                  active
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {item.label}
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1600px] w-full mx-auto px-4 sm:px-6 py-6">{children}</main>

      {/* Toast Notifications */}
      <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2.5 max-w-md w-[calc(100vw-2.5rem)] pointer-events-none">
        {toasts.map((toast) => {
          const styles =
            toast.tone === 'success'
              ? 'border-emerald-500/50 bg-slate-900/95 text-emerald-100 shadow-emerald-950/50'
              : toast.tone === 'warning'
                ? 'border-amber-500/50 bg-slate-900/95 text-amber-100 shadow-amber-950/50'
                : toast.tone === 'error'
                  ? 'border-rose-500/50 bg-slate-900/95 text-rose-100 shadow-rose-950/50'
                  : 'border-cyan-500/50 bg-slate-900/95 text-cyan-100 shadow-cyan-950/50';
          return (
            <div
              key={toast.id}
              className={`pointer-events-auto rounded-xl border px-4 py-3.5 shadow-2xl backdrop-blur flex items-start gap-3 ${styles}`}
            >
              {toast.tone === 'error' || toast.tone === 'warning' ? (
                <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5 text-amber-400" />
              ) : toast.tone === 'success' ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 mt-0.5 text-emerald-400" />
              ) : (
                <Info className="h-5 w-5 shrink-0 mt-0.5 text-cyan-400" />
              )}
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold leading-snug">{toast.title}</p>
                {toast.description && (
                  <p className="text-xs text-slate-300 mt-1 leading-relaxed">{toast.description}</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => onDismissToast(toast.id)}
                className="text-slate-400 hover:text-slate-100 p-0.5"
                aria-label="Cerrar notificación"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </div>
  );
};
