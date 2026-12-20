import React, { useEffect, useRef, useState } from 'react';
import { Film, Repeat, Volume2, VolumeX } from 'lucide-react';
import {
  GOAL_ZONE_LABELS,
  OUTCOME_LABELS,
  PLAY_TYPE_LABELS,
  SHOT_ORIGIN_LABELS,
  resolveJerseySwatch,
  type MatchEvent,
} from '../../types/domain';

interface ClipPlayerProps {
  event: MatchEvent | null;
  loop?: boolean;
  autoPlay?: boolean;
}

const SPEEDS = [0.5, 0.75, 1];

export const ClipPlayer: React.FC<ClipPlayerProps> = ({
  event,
  loop = true,
  autoPlay = true,
}) => {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [speed, setSpeed] = useState<number>(1);
  const [muted, setMuted] = useState<boolean>(true);
  const [isLooping, setIsLooping] = useState<boolean>(loop);

  useEffect(() => {
    setIsLooping(loop);
  }, [loop]);

  useEffect(() => {
    const vid = videoRef.current;
    if (!vid) return;
    vid.playbackRate = speed;
  }, [speed, event?.id]);

  if (!event) {
    return (
      <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-8 flex flex-col items-center justify-center text-center min-h-[300px]">
        <Film className="h-10 w-10 text-slate-600 mb-3" />
        <p className="text-sm font-semibold text-slate-300">Ningún clip seleccionado</p>
        <p className="text-xs text-slate-500 mt-1 max-w-xs">
          Seleccioná un evento de la lista o hacé clic en un cuadrante del arco para reproducir el clip.
        </p>
      </div>
    );
  }

  const outcomeColor =
    event.outcome === 'gol'
      ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
      : event.outcome === 'atajada'
        ? 'bg-sky-500/20 text-sky-300 border-sky-500/40'
        : event.outcome === 'palo'
          ? 'bg-amber-500/20 text-amber-300 border-amber-500/40'
          : 'bg-rose-500/20 text-rose-300 border-rose-500/40';

  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-2xl overflow-hidden flex flex-col">
      {/* Video Viewport */}
      <div className="relative bg-black aspect-video flex items-center justify-center">
        {event.has_clip && event.clip_url ? (
          <video
            key={event.id}
            ref={videoRef}
            src={event.clip_url}
            controls
            autoPlay={autoPlay}
            loop={isLooping}
            muted={muted}
            playsInline
            onLoadedMetadata={() => {
              if (videoRef.current) videoRef.current.playbackRate = speed;
            }}
            className="w-full h-full object-contain"
          />
        ) : (
          <div className="p-6 text-center max-w-sm">
            <Film className="h-10 w-10 text-slate-600 mx-auto mb-2.5" />
            <p className="text-sm font-semibold text-slate-200">Clip de video no disponible en disco</p>
            <p className="text-xs text-slate-400 mt-1">
              Si cargaste un JSON de prueba sin video original, o si FFmpeg aún está recortando, el
              evento igual se puede inspeccionar y validar.
            </p>
          </div>
        )}

        {/* Top-left timestamp pill */}
        <div className="absolute top-3 left-3 flex items-center gap-2 pointer-events-none">
          <span className="px-2.5 py-1 rounded-lg bg-slate-950/85 border border-slate-700 text-xs font-mono font-bold text-slate-100">
            {event.timestamp_mmss}
          </span>
          {event.team_name && (
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-950/85 border border-slate-700 text-xs font-semibold text-slate-100">
              <span
                className="w-2.5 h-2.5 rounded-full"
                style={{ backgroundColor: resolveJerseySwatch(event.team_color) }}
              />
              {event.team_name}
              {event.player_number != null && (
                <span className="font-mono text-emerald-300">#{event.player_number}</span>
              )}
            </span>
          )}
        </div>
      </div>

      {/* Playback Controls & Tactical Metadata */}
      <div className="p-4 flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            {event.outcome && (
              <span className={`px-2.5 py-0.5 rounded-full text-xs font-bold border ${outcomeColor}`}>
                {OUTCOME_LABELS[event.outcome]}
              </span>
            )}
            {event.play_type && (
              <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-800 text-slate-200 border border-slate-700">
                {PLAY_TYPE_LABELS[event.play_type]}
              </span>
            )}
            {event.shot_origin && (
              <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-slate-800 text-slate-300 border border-slate-700">
                {SHOT_ORIGIN_LABELS[event.shot_origin]}
              </span>
            )}
            {event.goal_zone != null && (
              <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold bg-indigo-500/20 text-indigo-200 border border-indigo-500/40">
                Arco #{event.goal_zone} ({GOAL_ZONE_LABELS[event.goal_zone]})
              </span>
            )}
          </div>

          {/* Speed & Loop Controls */}
          <div className="flex items-center gap-1">
            {SPEEDS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSpeed(s)}
                className={`px-2 py-1 rounded text-[11px] font-mono font-semibold border transition ${
                  speed === s
                    ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                    : 'bg-slate-950 text-slate-400 border-slate-800 hover:text-slate-200'
                }`}
              >
                {s}x
              </button>
            ))}
            <button
              type="button"
              onClick={() => setIsLooping((v) => !v)}
              title="Alternar bucle"
              className={`p-1.5 rounded border transition ${
                isLooping
                  ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40'
                  : 'bg-slate-950 text-slate-400 border-slate-800'
              }`}
            >
              <Repeat className="h-3.5 w-3.5" />
            </button>
            <button
              type="button"
              onClick={() => setMuted((v) => !v)}
              title="Silenciar / Activar audio"
              className="p-1.5 rounded border bg-slate-950 text-slate-300 border-slate-800 hover:border-slate-600"
            >
              {muted ? <VolumeX className="h-3.5 w-3.5" /> : <Volume2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>

        {event.ai_notes && (
          <p className="text-xs text-slate-300 bg-slate-950/70 border border-slate-800/80 rounded-xl px-3 py-2 leading-relaxed">
            <span className="text-slate-500 font-semibold mr-1.5">Nota IA:</span>
            {event.ai_notes}
          </p>
        )}
      </div>
    </div>
  );
};
