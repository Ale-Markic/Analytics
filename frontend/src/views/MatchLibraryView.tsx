import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  Clock,
  FileVideo,
  Link2,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
  Upload,
  AlertCircle,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import {
  SEGMENT_MODE_LABELS,
  formatMMSS,
  resolveJerseySwatch,
  type AppView,
  type JobProgress,
  type Match,
  type SegmentMode,
} from '../types/domain';
import type { ToastItem } from '../components/layout/AppShell';

interface MatchLibraryViewProps {
  matches: Match[];
  selectedMatchId: number | null;
  onSelectMatch: (matchId: number) => void;
  onMatchesChanged: () => Promise<void>;
  onNavigate: (view: AppView) => void;
  onToast: (toast: Omit<ToastItem, 'id'>) => void;
}

const COLOR_PRESETS = ['Azul', 'Rojo', 'Blanco', 'Negro', 'Verde', 'Amarillo', 'Celeste', 'Naranja'];

export const MatchLibraryView: React.FC<MatchLibraryViewProps> = ({
  matches,
  selectedMatchId,
  onSelectMatch,
  onMatchesChanged,
  onNavigate,
  onToast,
}) => {
  const [inputMode, setInputMode] = useState<'upload' | 'url'>('upload');
  const [title, setTitle] = useState('');
  const [url, setUrl] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [homeName, setHomeName] = useState('');
  const [homeColor, setHomeColor] = useState('Azul');
  const [awayName, setAwayName] = useState('');
  const [awayColor, setAwayColor] = useState('Blanco');
  const [segmentMode, setSegmentMode] = useState<SegmentMode>('halves');
  const [submitting, setSubmitting] = useState(false);
  const [uploadPct, setUploadPct] = useState<number | null>(null);
  const [liveJobs, setLiveJobs] = useState<Record<number, JobProgress>>({});
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Poll progress for any match currently downloading or segmenting
  useEffect(() => {
    const inFlight = matches.filter((m) =>
      ['pending', 'downloading', 'segmenting'].includes(m.status),
    );
    if (inFlight.length === 0) return;

    const timer = window.setInterval(async () => {
      let shouldReload = false;
      const updates: Record<number, JobProgress> = {};
      await Promise.all(
        inFlight.map(async (m) => {
          try {
            const prog = await api.getMatchProgress(m.id);
            if (prog) {
              updates[m.id] = prog;
              if (prog.status === 'completed' || prog.status === 'failed') {
                shouldReload = true;
              }
            }
          } catch {
            // ignore transient polling error
          }
        }),
      );
      if (Object.keys(updates).length > 0) {
        setLiveJobs((prev) => ({ ...prev, ...updates }));
      }
      if (shouldReload) {
        await onMatchesChanged();
      }
    }, 1200);

    return () => window.clearInterval(timer);
  }, [matches, onMatchesChanged]);

  const detectedUrlBadge = (() => {
    const trimmed = url.trim().toLowerCase();
    if (!trimmed) return null;
    if (trimmed.includes('drive.google.com') || trimmed.includes('docs.google.com')) {
      return { label: 'Google Drive detectado', cls: 'bg-amber-500/15 text-amber-300 border-amber-500/40' };
    }
    if (trimmed.includes('youtube.com') || trimmed.includes('youtu.be')) {
      return { label: 'YouTube detectado', cls: 'bg-rose-500/15 text-rose-300 border-rose-500/40' };
    }
    return { label: 'URL de video', cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/40' };
  })();

  const handleFilePick = (picked: File | null) => {
    if (!picked) return;
    setFile(picked);
    if (!title.trim()) {
      setTitle(picked.name.replace(/\.[^.]+$/, ''));
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !homeName.trim() || !awayName.trim()) {
      onToast({
        tone: 'warning',
        title: 'Faltan datos del partido',
        description: 'Completá título, nombre de ambos equipos y colores de camiseta.',
      });
      return;
    }

    if (inputMode === 'upload' && !file) {
      onToast({
        tone: 'warning',
        title: 'Seleccioná un archivo .mp4',
        description: 'Arrastrá el video al área de carga o elegilo desde tu disco.',
      });
      return;
    }

    if (inputMode === 'url' && !url.trim()) {
      onToast({
        tone: 'warning',
        title: 'Pegá un link de YouTube o Google Drive',
      });
      return;
    }

    setSubmitting(true);
    setUploadPct(inputMode === 'upload' ? 0 : null);
    try {
      const res =
        inputMode === 'upload' && file
          ? await api.uploadMatchVideo(
              {
                file,
                title: title.trim(),
                home_team_name: homeName.trim(),
                home_jersey_color: homeColor.trim(),
                away_team_name: awayName.trim(),
                away_jersey_color: awayColor.trim(),
                segment_mode: segmentMode,
              },
              (pct) => setUploadPct(pct),
            )
          : await api.createMatchFromUrl({
              title: title.trim(),
              url: url.trim(),
              home_team_name: homeName.trim(),
              home_jersey_color: homeColor.trim(),
              away_team_name: awayName.trim(),
              away_jersey_color: awayColor.trim(),
              segment_mode: segmentMode,
            });

      onSelectMatch(res.match.id);
      await onMatchesChanged();
      setTitle('');
      setUrl('');
      setFile(null);
      setUploadPct(null);
      onToast({
        tone: 'success',
        title: 'Partido en procesamiento',
        description:
          'El backend está preparando el video original y generando los segmentos livianos para Gemini.',
      });
    } catch (err) {
      const msg = err instanceof ApiError ? err.message : 'Error inesperado al crear el partido.';
      onToast({ tone: 'error', title: 'No se pudo cargar el partido', description: msg });
    } finally {
      setSubmitting(false);
      setUploadPct(null);
    }
  };

  const handleDelete = async (match: Match) => {
    if (!window.confirm(`¿Eliminar "${match.title}" y todos sus segmentos/clips?`)) return;
    try {
      await api.deleteMatch(match.id);
      await onMatchesChanged();
      onToast({ tone: 'info', title: 'Partido eliminado', description: match.title });
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'No se pudo eliminar',
        description: err instanceof Error ? err.message : undefined,
      });
    }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
      {/* Left: New Match Form */}
      <section className="xl:col-span-5 bg-slate-900/90 border border-slate-800 rounded-2xl p-6 flex flex-col gap-5 h-fit">
        <div>
          <h2 className="text-lg font-bold text-slate-50 flex items-center gap-2">
            <Plus className="h-5 w-5 text-emerald-400" />
            Nuevo Partido
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Subí un <code className="text-slate-200">.mp4</code> local o pegá un link de YouTube /
            Google Drive. El original se guarda en alta calidad y se segmenta automáticamente para
            Gemini.
          </p>
        </div>

        {/* Source Switcher */}
        <div className="grid grid-cols-2 gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800">
          <button
            type="button"
            onClick={() => setInputMode('upload')}
            className={`flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-semibold transition ${
              inputMode === 'upload'
                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Upload className="h-4 w-4" />
            Subir .mp4 local
          </button>
          <button
            type="button"
            onClick={() => setInputMode('url')}
            className={`flex items-center justify-center gap-2 py-2 rounded-lg text-xs font-semibold transition ${
              inputMode === 'url'
                ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/40'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Link2 className="h-4 w-4" />
            YouTube / Google Drive
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {inputMode === 'upload' ? (
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setIsDragging(true);
              }}
              onDragLeave={() => setIsDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setIsDragging(false);
                const dropped = e.dataTransfer.files?.[0];
                if (dropped) handleFilePick(dropped);
              }}
              onClick={() => fileInputRef.current?.click()}
              className={`cursor-pointer rounded-xl border-2 border-dashed p-6 text-center transition ${
                isDragging
                  ? 'border-emerald-400 bg-emerald-500/10'
                  : file
                    ? 'border-emerald-500/50 bg-emerald-500/5'
                    : 'border-slate-700 bg-slate-950/60 hover:border-slate-500'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept="video/mp4,video/*,.mp4,.mov,.mkv,.webm"
                className="hidden"
                onChange={(e) => handleFilePick(e.target.files?.[0] ?? null)}
              />
              <FileVideo
                className={`h-8 w-8 mx-auto mb-2 ${file ? 'text-emerald-400' : 'text-slate-500'}`}
              />
              {file ? (
                <div>
                  <p className="text-sm font-semibold text-emerald-200 truncate">{file.name}</p>
                  <p className="text-xs text-slate-400 mt-0.5 font-mono">
                    {(file.size / (1024 * 1024)).toFixed(1)} MB · Clic para cambiar
                  </p>
                </div>
              ) : (
                <div>
                  <p className="text-sm font-semibold text-slate-200">
                    Arrastrá tu archivo .mp4 acá
                  </p>
                  <p className="text-xs text-slate-500 mt-1">o hacé clic para elegirlo del disco</p>
                </div>
              )}
            </div>
          ) : (
            <div className="flex flex-col gap-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-slate-300">
                  Link de YouTube o Google Drive
                </label>
                {detectedUrlBadge && (
                  <span
                    className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${detectedUrlBadge.cls}`}
                  >
                    {detectedUrlBadge.label}
                  </span>
                )}
              </div>
              <input
                type="url"
                value={url}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.youtube.com/watch?v=... o https://drive.google.com/file/d/..."
                className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-emerald-500"
              />
            </div>
          )}

          {/* Match Title */}
          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-semibold text-slate-300">Título del partido</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Ej: Liga Honor Fecha 4 — Sedalo vs. River"
              className="w-full rounded-xl bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-emerald-500"
            />
          </div>

          {/* Teams & Jersey Colors */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 flex flex-col gap-2.5">
              <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                Equipo Local (Home)
              </span>
              <input
                type="text"
                value={homeName}
                onChange={(e) => setHomeName(e.target.value)}
                placeholder="Nombre local"
                className="w-full rounded-lg bg-slate-900 border border-slate-800 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-emerald-500"
              />
              <div className="flex items-center gap-2">
                <span
                  className="w-5 h-5 rounded-full border border-slate-600 shrink-0"
                  style={{ backgroundColor: resolveJerseySwatch(homeColor) }}
                />
                <input
                  type="text"
                  value={homeColor}
                  onChange={(e) => setHomeColor(e.target.value)}
                  placeholder="Color camiseta"
                  className="w-full rounded-lg bg-slate-900 border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-emerald-500"
                />
              </div>
              <div className="flex flex-wrap gap-1">
                {COLOR_PRESETS.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setHomeColor(c)}
                    className={`px-1.5 py-0.5 rounded text-[10px] border transition ${
                      homeColor === c
                        ? 'border-emerald-400 text-emerald-200 bg-emerald-500/15'
                        : 'border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl bg-slate-950/70 border border-slate-800 p-3.5 flex flex-col gap-2.5">
              <span className="text-[11px] font-bold uppercase tracking-wider text-cyan-400">
                Equipo Visitante (Away)
              </span>
              <input
                type="text"
                value={awayName}
                onChange={(e) => setAwayName(e.target.value)}
                placeholder="Nombre visitante"
                className="w-full rounded-lg bg-slate-900 border border-slate-800 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-cyan-500"
              />
              <div className="flex items-center gap-2">
                <span
                  className="w-5 h-5 rounded-full border border-slate-600 shrink-0"
                  style={{ backgroundColor: resolveJerseySwatch(awayColor) }}
                />
                <input
                  type="text"
                  value={awayColor}
                  onChange={(e) => setAwayColor(e.target.value)}
                  placeholder="Color camiseta"
                  className="w-full rounded-lg bg-slate-900 border border-slate-800 px-2.5 py-1.5 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
                />
              </div>
              <div className="flex flex-wrap gap-1">
                {COLOR_PRESETS.map((c) => (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setAwayColor(c)}
                    className={`px-1.5 py-0.5 rounded text-[10px] border transition ${
                      awayColor === c
                        ? 'border-cyan-400 text-cyan-200 bg-cyan-500/15'
                        : 'border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {c}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Segment Mode */}
          <div className="flex flex-col gap-1.5">
            <label className="text-xs font-semibold text-slate-300">
              Segmentación liviana para Gemini
            </label>
            <div className="grid grid-cols-3 gap-2">
              {(['halves', '15min', '30min'] as SegmentMode[]).map((mode) => (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setSegmentMode(mode)}
                  className={`px-3 py-2 rounded-xl text-xs font-semibold border transition ${
                    segmentMode === mode
                      ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                      : 'bg-slate-950 text-slate-400 border-slate-800 hover:border-slate-600'
                  }`}
                >
                  {mode === 'halves' ? '2 Tiempos' : mode === '15min' ? '15 min' : '30 min'}
                </button>
              ))}
            </div>
            <p className="text-[11px] text-slate-500">{SEGMENT_MODE_LABELS[segmentMode]}</p>
          </div>

          {uploadPct !== null && (
            <div className="flex flex-col gap-1">
              <div className="flex justify-between text-xs text-slate-300 font-mono">
                <span>Subiendo video al backend...</span>
                <span>{uploadPct}%</span>
              </div>
              <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                <div
                  className="h-full bg-emerald-500 transition-all duration-200"
                  style={{ width: `${uploadPct}%` }}
                />
              </div>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-bold text-sm transition flex items-center justify-center gap-2 shadow-lg shadow-emerald-500/20"
          >
            {submitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Procesando...
              </>
            ) : (
              <>
                <Upload className="h-4 w-4" />
                Cargar y Generar Segmentos
              </>
            )}
          </button>
        </form>
      </section>

      {/* Right: Match Library */}
      <section className="xl:col-span-7 flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-slate-50">Biblioteca de Partidos</h2>
            <p className="text-xs text-slate-400">
              {matches.length} partido(s) en almacenamiento local
            </p>
          </div>
        </div>

        {matches.length === 0 ? (
          <div className="bg-slate-900/60 border border-dashed border-slate-800 rounded-2xl p-12 text-center">
            <FileVideo className="h-12 w-12 text-slate-700 mx-auto mb-3" />
            <h3 className="text-sm font-bold text-slate-200">Todavía no hay partidos</h3>
            <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
              Cargá tu primer partido desde el panel izquierdo (.mp4, YouTube o Google Drive) para
              generar segmentos livianos y empezar a analizar con Gemini.
            </p>
          </div>
        ) : (
          <div className="flex flex-col gap-3.5">
            {matches.map((match) => {
              const isSelected = match.id === selectedMatchId;
              const job = liveJobs[match.id] || match.active_job;
              const isProcessing = ['pending', 'downloading', 'segmenting'].includes(match.status);
              const home = match.teams.find((t) => t.side === 'home');
              const away = match.teams.find((t) => t.side === 'away');

              return (
                <article
                  key={match.id}
                  onClick={() => onSelectMatch(match.id)}
                  className={`cursor-pointer rounded-2xl border p-5 transition-all ${
                    isSelected
                      ? 'bg-slate-900 border-emerald-500/50 shadow-lg shadow-emerald-950/30'
                      : 'bg-slate-900/75 border-slate-800 hover:border-slate-700'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="text-base font-bold text-slate-50 truncate">{match.title}</h3>
                        <span className="text-[10px] font-mono uppercase px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                          {match.source}
                        </span>
                        {match.status === 'ready' && (
                          <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/40">
                            Listo
                          </span>
                        )}
                        {isProcessing && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/40">
                            <Loader2 className="h-3 w-3 animate-spin" />
                            {match.status === 'downloading' ? 'Descargando' : 'Segmentando'}
                          </span>
                        )}
                        {match.status === 'error' && (
                          <span className="inline-flex items-center gap-1 text-[10px] font-semibold px-2 py-0.5 rounded-full bg-rose-500/15 text-rose-300 border border-rose-500/40">
                            <AlertCircle className="h-3 w-3" />
                            Error
                          </span>
                        )}
                      </div>

                      {/* Teams Row */}
                      <div className="flex flex-wrap items-center gap-3 mt-2 text-xs text-slate-300">
                        {home && (
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              className="w-3 h-3 rounded-full border border-slate-600"
                              style={{ backgroundColor: resolveJerseySwatch(home.jersey_color) }}
                            />
                            <strong>{home.name}</strong>
                            <span className="text-slate-500">({home.jersey_color})</span>
                          </span>
                        )}
                        <span className="text-slate-600 font-bold">vs</span>
                        {away && (
                          <span className="inline-flex items-center gap-1.5">
                            <span
                              className="w-3 h-3 rounded-full border border-slate-600"
                              style={{ backgroundColor: resolveJerseySwatch(away.jersey_color) }}
                            />
                            <strong>{away.name}</strong>
                            <span className="text-slate-500">({away.jersey_color})</span>
                          </span>
                        )}
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleDelete(match);
                      }}
                      title="Eliminar partido"
                      className="p-2 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-rose-500/10 transition"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  {/* Live Progress Bar */}
                  {isProcessing && (
                    <div className="mt-4 bg-slate-950/80 border border-slate-800 rounded-xl p-3">
                      <div className="flex items-center justify-between text-xs mb-1.5">
                        <span className="text-cyan-200 font-medium truncate pr-2">
                          {job?.message || match.status_message || 'Procesando...'}
                        </span>
                        <span className="font-mono text-cyan-300 font-bold">
                          {Math.round(job?.progress ?? 10)}%
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-cyan-500 to-emerald-400 transition-all duration-300"
                          style={{ width: `${Math.max(6, job?.progress ?? 10)}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {match.status === 'error' && match.status_message && (
                    <div className="mt-3 rounded-xl bg-rose-950/40 border border-rose-500/30 px-3 py-2 text-xs text-rose-200">
                      {match.status_message}
                    </div>
                  )}

                  {/* Stats & Quick Actions */}
                  <div className="mt-4 pt-3.5 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-4 text-xs text-slate-400 font-mono">
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5 text-slate-500" />
                        {formatMMSS(match.duration_seconds)}
                      </span>
                      <span>
                        Segmentos:{' '}
                        <strong className="text-slate-200">
                          {match.imported_segment_count}/{match.segment_count}
                        </strong>
                      </span>
                      <span>
                        Eventos: <strong className="text-slate-200">{match.event_count}</strong>
                      </span>
                      {match.low_confidence_count > 0 && (
                        <span className="text-amber-300">
                          A validar: <strong>{match.low_confidence_count}</strong>
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={match.status !== 'ready'}
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectMatch(match.id);
                          onNavigate('analysis');
                        }}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25 disabled:opacity-40 transition"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        Analizar
                        <ArrowRight className="h-3 w-3" />
                      </button>
                      {match.event_count > 0 && (
                        <>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onSelectMatch(match.id);
                              onNavigate('dashboard');
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 text-slate-200 hover:bg-slate-700 transition"
                          >
                            <BarChart3 className="h-3.5 w-3.5" />
                            Dashboard
                          </button>
                          <button
                            type="button"
                            onClick={(e) => {
                              e.stopPropagation();
                              onSelectMatch(match.id);
                              onNavigate('validation');
                            }}
                            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg text-xs font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30 hover:bg-amber-500/25 transition"
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Validar
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
};
