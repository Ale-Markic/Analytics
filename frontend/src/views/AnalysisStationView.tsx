import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  ClipboardCopy,
  Eye,
  EyeOff,
  FlaskConical,
  FolderOpen,
  Loader2,
  Scissors,
  Sparkles,
} from 'lucide-react';
import { api, ApiError } from '../api/client';
import {
  formatMMSS,
  type AppView,
  type JobProgress,
  type Match,
  type VideoSegment,
} from '../types/domain';
import type { ToastItem } from '../components/layout/AppShell';

interface AnalysisStationViewProps {
  match: Match | null;
  onRefreshMatches: () => Promise<void>;
  onNavigate: (view: AppView) => void;
  onToast: (toast: Omit<ToastItem, 'id'>) => void;
}

async function copyTextToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // fallback below
  }
  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.left = '-9999px';
    document.body.appendChild(textarea);
    textarea.focus();
    textarea.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(textarea);
    return ok;
  } catch {
    return false;
  }
}

export const AnalysisStationView: React.FC<AnalysisStationViewProps> = ({
  match,
  onRefreshMatches,
  onNavigate,
  onToast,
}) => {
  const [segments, setSegments] = useState<VideoSegment[]>([]);
  const [selectedSegmentId, setSelectedSegmentId] = useState<number | null>(null);
  const [loadingSegments, setLoadingSegments] = useState(false);

  const [promptText, setPromptText] = useState<string>('');
  const [showPromptPreview, setShowPromptPreview] = useState(false);
  const [rawJson, setRawJson] = useState('');
  const [importErrors, setImportErrors] = useState<string[]>([]);
  const [importing, setImporting] = useState(false);
  const [clipJob, setClipJob] = useState<JobProgress | null>(null);

  const loadSegments = useCallback(async () => {
    if (!match) {
      setSegments([]);
      setSelectedSegmentId(null);
      return;
    }
    setLoadingSegments(true);
    try {
      const list = await api.listSegments(match.id);
      setSegments(list);
      setSelectedSegmentId((prev) =>
        prev && list.some((s) => s.id === prev) ? prev : (list[0]?.id ?? null),
      );
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'Error cargando segmentos',
        description: err instanceof Error ? err.message : undefined,
      });
    } finally {
      setLoadingSegments(false);
    }
  }, [match, onToast]);

  useEffect(() => {
    loadSegments();
  }, [loadSegments]);

  const selectedSegment = segments.find((s) => s.id === selectedSegmentId) ?? null;

  // Fetch prompt whenever selected segment changes
  useEffect(() => {
    if (!selectedSegment) {
      setPromptText('');
      setClipJob(null);
      return;
    }
    setClipJob(selectedSegment.clip_job ?? null);
    setImportErrors([]);
    api
      .getSegmentPrompt(selectedSegment.id)
      .then((res) => setPromptText(res.prompt))
      .catch(() => setPromptText(''));
  }, [selectedSegment?.id]);

  // Poll clip-cutting progress while running
  useEffect(() => {
    if (!selectedSegment || !clipJob) return;
    if (clipJob.status !== 'queued' && clipJob.status !== 'running') return;

    const timer = window.setInterval(async () => {
      try {
        const prog = await api.getSegmentClipsProgress(selectedSegment.id);
        if (prog) {
          setClipJob(prog);
          if (prog.status === 'completed' || prog.status === 'failed') {
            await loadSegments();
            await onRefreshMatches();
          }
        }
      } catch {
        // ignore transient poll error
      }
    }, 900);

    return () => window.clearInterval(timer);
  }, [selectedSegment, clipJob, loadSegments, onRefreshMatches]);

  if (!match) {
    return (
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-12 text-center">
        <Sparkles className="h-10 w-10 text-slate-600 mx-auto mb-3" />
        <h2 className="text-base font-bold text-slate-200">Seleccioná un partido primero</h2>
        <p className="text-xs text-slate-400 mt-1">
          Andá a la Biblioteca para subir un partido o elegir uno existente.
        </p>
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

  const ensurePrompt = async (seg: VideoSegment): Promise<string> => {
    if (promptText) return promptText;
    const res = await api.getSegmentPrompt(seg.id);
    setPromptText(res.prompt);
    return res.prompt;
  };

  // Primary 1-Click Bridge: Copy Prompt + Open Folder Selecting File + Open Gemini
  const handleSendToGemini = async () => {
    if (!selectedSegment) return;
    try {
      const prompt = await ensurePrompt(selectedSegment);
      const copied = await copyTextToClipboard(prompt);

      let folderOpened = true;
      try {
        await api.openSegmentFolder(selectedSegment.id);
      } catch (err) {
        folderOpened = false;
        onToast({
          tone: 'warning',
          title: 'No se pudo abrir la carpeta automáticamente',
          description: err instanceof ApiError ? err.message : 'Verificá que el archivo exista.',
        });
      }

      const popup = window.open('https://gemini.google.com/app', '_blank', 'noopener,noreferrer');

      onToast({
        tone: copied && folderOpened ? 'success' : 'info',
        title: 'Prompt copiado y carpeta abierta: arrastrá el video a Gemini y apretá Ctrl + V',
        description: popup
          ? 'Cuando Gemini termine, copiá el bloque JSON y pegalo abajo para importar y recortar los clips.'
          : 'Si el navegador bloqueó la pestaña de Gemini, abrí https://gemini.google.com/app manualmente.',
      });
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'Error iniciando el puente con Gemini',
        description: err instanceof Error ? err.message : undefined,
      });
    }
  };

  const handleCopyPromptOnly = async () => {
    if (!selectedSegment) return;
    const prompt = await ensurePrompt(selectedSegment);
    const ok = await copyTextToClipboard(prompt);
    onToast({
      tone: ok ? 'success' : 'error',
      title: ok ? 'Prompt táctico copiado al portapapeles' : 'No se pudo copiar al portapapeles',
    });
  };

  const handleOpenFolderOnly = async () => {
    if (!selectedSegment) return;
    try {
      await api.openSegmentFolder(selectedSegment.id);
      onToast({
        tone: 'info',
        title: 'Carpeta abierta con el segmento seleccionado',
        description: selectedSegment.file_path,
      });
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'No se pudo abrir la carpeta',
        description: err instanceof ApiError ? err.message : undefined,
      });
    }
  };

  const handleLoadMockJson = async () => {
    if (!selectedSegment) return;
    try {
      const mock = await api.getSegmentMockJson(selectedSegment.id);
      setRawJson(mock.raw_json);
      setImportErrors([]);
      onToast({
        tone: 'info',
        title: 'JSON de prueba cargado en el editor',
        description: 'Revisalo y apretá "Importar y Recortar Clips" para probar el flujo completo.',
      });
    } catch (err) {
      onToast({
        tone: 'error',
        title: 'Error generando JSON de prueba',
        description: err instanceof Error ? err.message : undefined,
      });
    }
  };

  const handleImportJson = async () => {
    if (!selectedSegment) return;
    if (!rawJson.trim()) {
      onToast({
        tone: 'warning',
        title: 'Pegá primero el JSON de Gemini',
        description: 'También podés usar "Cargar JSON de prueba" para testear la app entera.',
      });
      return;
    }

    setImporting(true);
    setImportErrors([]);
    try {
      const result = await api.importSegmentJson(selectedSegment.id, rawJson, true);
      onToast({
        tone: 'success',
        title: `¡${result.imported_count} eventos importados!`,
        description: `${result.message} FFmpeg está recortando los clips de ~5s en segundo plano.`,
      });
      if (result.clip_job_id) {
        const prog = await api.getSegmentClipsProgress(selectedSegment.id);
        setClipJob(prog);
      }
      await loadSegments();
      await onRefreshMatches();
    } catch (err) {
      if (err instanceof ApiError) {
        setImportErrors(err.details.length > 0 ? err.details : [err.message]);
        onToast({
          tone: 'error',
          title: 'Error validando el JSON de Gemini',
          description: err.message,
        });
      } else {
        onToast({ tone: 'error', title: 'Error inesperado al importar el JSON' });
      }
    } finally {
      setImporting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      {/* Left Column: Segment Cards */}
      <aside className="lg:col-span-4 flex flex-col gap-3">
        <div>
          <h2 className="text-lg font-bold text-slate-50">Segmentos de {match.title}</h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Elegí un segmento liviano para enviarlo a Gemini e importar su análisis táctico.
          </p>
        </div>

        {loadingSegments ? (
          <div className="bg-slate-900 border border-slate-800 rounded-2xl p-8 flex items-center justify-center gap-2 text-xs text-slate-400">
            <Loader2 className="h-4 w-4 animate-spin" />
            Cargando segmentos...
          </div>
        ) : segments.length === 0 ? (
          <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-6 text-xs text-slate-400">
            Este partido todavía no tiene segmentos generados. Verificá su progreso en la Biblioteca.
          </div>
        ) : (
          segments.map((seg) => {
            const active = seg.id === selectedSegmentId;
            const imported = seg.status === 'imported';
            return (
              <button
                key={seg.id}
                type="button"
                onClick={() => setSelectedSegmentId(seg.id)}
                className={`w-full text-left rounded-2xl border p-4 transition-all ${
                  active
                    ? 'bg-slate-900 border-emerald-500/60 shadow-lg shadow-emerald-950/30'
                    : 'bg-slate-900/60 border-slate-800 hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-bold text-slate-100">{seg.label}</span>
                  <span
                    className={`text-[10px] font-bold uppercase px-2 py-0.5 rounded-full border ${
                      imported
                        ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/40'
                        : 'bg-amber-500/15 text-amber-300 border-amber-500/40'
                    }`}
                  >
                    {imported ? 'Importado' : 'Pendiente'}
                  </span>
                </div>

                <div className="mt-2 flex items-center justify-between text-xs text-slate-400 font-mono">
                  <span>
                    {formatMMSS(seg.start_offset_seconds)} → {formatMMSS(seg.end_offset_seconds)}
                  </span>
                  <span>
                    {seg.file_size_mb != null ? `${seg.file_size_mb} MB` : 'Sin archivo'}
                  </span>
                </div>

                <div className="mt-2.5 pt-2.5 border-t border-slate-800/80 flex items-center justify-between text-[11px] text-slate-400">
                  <span>
                    Eventos: <strong className="text-slate-200">{seg.event_count}</strong>
                  </span>
                  <span>
                    Clips: <strong className="text-emerald-300">{seg.clips_ready_count}</strong>
                  </span>
                  {seg.low_confidence_count > 0 && (
                    <span className="text-amber-300 font-semibold">
                      {seg.low_confidence_count} dudosos
                    </span>
                  )}
                </div>
              </button>
            );
          })
        )}
      </aside>

      {/* Right Column: Gemini Bridge Station */}
      <section className="lg:col-span-8 flex flex-col gap-5">
        {selectedSegment ? (
          <>
            {/* Bridge Action Card */}
            <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 flex flex-col gap-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">
                    Paso 1 · Puente rápido sin API Key
                  </span>
                  <h3 className="text-lg font-bold text-slate-50 mt-0.5">
                    {selectedSegment.label}
                  </h3>
                  <p className="text-xs text-slate-400 mt-1 font-mono break-all">
                    Archivo: {selectedSegment.file_path}
                  </p>
                </div>
                <span className="px-3 py-1 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-slate-300">
                  Offset: +{formatMMSS(selectedSegment.start_offset_seconds)}
                </span>
              </div>

              {/* Primary 1-Click CTA */}
              <button
                type="button"
                onClick={handleSendToGemini}
                className="w-full py-4 px-6 rounded-2xl bg-gradient-to-r from-emerald-500 via-teal-400 to-cyan-400 hover:brightness-110 text-slate-950 font-extrabold text-base shadow-xl shadow-emerald-500/20 transition flex items-center justify-center gap-3"
              >
                <Sparkles className="h-5 w-5 stroke-[2.4]" />
                Enviar a Gemini Neon
              </button>

              {/* Secondary Individual Actions */}
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={handleCopyPromptOnly}
                  className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-800 hover:border-slate-600 text-xs font-semibold text-slate-200 transition"
                >
                  <ClipboardCopy className="h-3.5 w-3.5 text-emerald-400" />
                  Solo copiar prompt
                </button>
                <button
                  type="button"
                  onClick={handleOpenFolderOnly}
                  className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-slate-950 border border-slate-800 hover:border-slate-600 text-xs font-semibold text-slate-200 transition"
                >
                  <FolderOpen className="h-3.5 w-3.5 text-cyan-400" />
                  Solo abrir carpeta
                </button>
                <button
                  type="button"
                  onClick={handleLoadMockJson}
                  className="inline-flex items-center gap-2 px-3.5 py-2 rounded-xl bg-indigo-500/15 border border-indigo-500/40 hover:bg-indigo-500/25 text-xs font-semibold text-indigo-200 transition"
                >
                  <FlaskConical className="h-3.5 w-3.5" />
                  Cargar JSON de prueba
                </button>
                <button
                  type="button"
                  onClick={() => setShowPromptPreview((v) => !v)}
                  className="ml-auto inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium text-slate-400 hover:text-slate-200 transition"
                >
                  {showPromptPreview ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  {showPromptPreview ? 'Ocultar prompt' : 'Ver prompt completo'}
                </button>
              </div>

              {showPromptPreview && (
                <pre className="max-h-72 overflow-auto rounded-xl bg-slate-950 border border-slate-800 p-4 text-[11px] font-mono text-slate-300 whitespace-pre-wrap leading-relaxed">
                  {promptText || 'Cargando prompt...'}
                </pre>
              )}
            </div>

            {/* Step 2: Paste JSON & Cut Clips */}
            <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 flex flex-col gap-4">
              <div>
                <span className="text-[11px] font-bold uppercase tracking-wider text-cyan-400">
                  Paso 2 · Importación y Recorte Automático de Clips
                </span>
                <h3 className="text-base font-bold text-slate-50 mt-0.5">
                  Pegá la respuesta de Gemini (JSON o bloque completo)
                </h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  El parser tolerante limpia texto extra o markdown, suma el offset{' '}
                  <code className="text-slate-200">
                    +{formatMMSS(selectedSegment.start_offset_seconds)}
                  </code>{' '}
                  y recorta clips de ~5s en alta calidad desde el video original.
                </p>
              </div>

              <textarea
                value={rawJson}
                onChange={(e) => setRawJson(e.target.value)}
                rows={11}
                placeholder='Pegá acá la respuesta de Gemini (ej. ```json { "segment_summary": "...", "events": [...] } ```)'
                className="w-full rounded-xl bg-slate-950 border border-slate-800 p-4 text-xs font-mono text-slate-100 placeholder:text-slate-600 focus:outline-none focus:border-emerald-500 resize-y"
              />

              {importErrors.length > 0 && (
                <div className="rounded-xl bg-rose-950/40 border border-rose-500/40 p-4 flex flex-col gap-1.5">
                  <div className="flex items-center gap-2 text-xs font-bold text-rose-300">
                    <AlertTriangle className="h-4 w-4" />
                    Errores de validación detectados:
                  </div>
                  <ul className="list-disc pl-5 text-xs text-rose-200 space-y-1">
                    {importErrors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3">
                <button
                  type="button"
                  disabled={importing}
                  onClick={handleImportJson}
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-bold text-sm shadow-lg shadow-emerald-500/20 transition"
                >
                  {importing ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Validando e importando...
                    </>
                  ) : (
                    <>
                      <Scissors className="h-4 w-4" />
                      Importar y Recortar Clips
                    </>
                  )}
                </button>

                {selectedSegment.event_count > 0 && (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => onNavigate('dashboard')}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs font-semibold text-slate-100 transition"
                    >
                      <BarChart3 className="h-3.5 w-3.5 text-emerald-400" />
                      Ver Dashboard
                    </button>
                    <button
                      type="button"
                      onClick={() => onNavigate('validation')}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-amber-500/15 border border-amber-500/40 hover:bg-amber-500/25 text-xs font-semibold text-amber-200 transition"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Ir a Validación ({selectedSegment.low_confidence_count})
                    </button>
                  </div>
                )}
              </div>

              {/* Clip Cutting Progress */}
              {clipJob && (
                <div className="rounded-xl bg-slate-950 border border-slate-800 p-4 flex flex-col gap-2">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-slate-200 flex items-center gap-2">
                      {clipJob.status === 'running' || clipJob.status === 'queued' ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-emerald-400" />
                      ) : (
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                      )}
                      {clipJob.message}
                    </span>
                    <span className="font-mono text-emerald-300 font-bold">
                      {clipJob.completed_items}/{clipJob.total_items} ({Math.round(clipJob.progress)}%)
                    </span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-emerald-500 to-cyan-400 transition-all duration-300"
                      style={{ width: `${clipJob.progress}%` }}
                    />
                  </div>
                </div>
              )}

              {selectedSegment.segment_summary && (
                <div className="rounded-xl bg-slate-950/60 border border-slate-800/80 p-4 text-xs text-slate-300 leading-relaxed">
                  <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500 block mb-1">
                    Resumen táctico importado
                  </span>
                  {selectedSegment.segment_summary}
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="bg-slate-900/60 border border-slate-800 rounded-2xl p-10 text-center text-xs text-slate-400">
            Seleccioná un segmento a la izquierda para comenzar el análisis.
          </div>
        )}
      </section>
    </div>
  );
};
