import React from 'react';
import type { GoalkeeperHeatmap, HeatmapCell } from '../../types/domain';

interface GoalHeatmap3x3Props {
  heatmap: GoalkeeperHeatmap;
  selectedZone: number | null;
  onSelectZone: (zone: number | null) => void;
}

function getCellHeatStyle(cell: HeatmapCell, maxShots: number): React.CSSProperties {
  if (cell.shots === 0) {
    return { backgroundColor: 'rgba(15, 23, 42, 0.75)' };
  }
  const intensity = Math.max(0.22, Math.min(0.88, cell.shots / Math.max(1, maxShots)));
  // High goal % shifts toward hot emerald/amber/crimson; low goal % (high saves) shifts toward sky/blue
  if (cell.goal_pct >= 65) {
    return { backgroundColor: `rgba(239, 68, 68, ${intensity * 0.72})` };
  }
  if (cell.goal_pct >= 40) {
    return { backgroundColor: `rgba(245, 158, 11, ${intensity * 0.68})` };
  }
  return { backgroundColor: `rgba(14, 165, 233, ${intensity * 0.65})` };
}

export const GoalHeatmap3x3: React.FC<GoalHeatmap3x3Props> = ({
  heatmap,
  selectedZone,
  onSelectZone,
}) => {
  const maxShots = Math.max(1, ...heatmap.cells.map((c) => c.shots));

  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-bold text-slate-100">
            Mapa de Calor del Arco (3×3)
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Perspectiva del lanzador mirando el arco · Clic en cualquier cuadrante para filtrar clips
          </p>
        </div>
        {selectedZone !== null && (
          <button
            type="button"
            onClick={() => onSelectZone(null)}
            className="text-xs px-2.5 py-1 rounded-lg bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 hover:bg-emerald-500/25 transition"
          >
            Ver los 9 cuadrantes
          </button>
        )}
      </div>

      {/* Handball Goal Frame */}
      <div className="relative pt-3 px-3 pb-1 rounded-t-xl bg-slate-950/90 border border-slate-800">
        {/* Crossbar */}
        <div className="h-2.5 w-full rounded-t-sm goal-post-stripes shadow" />
        <div className="flex">
          {/* Left Post */}
          <div className="w-2.5 goal-post-stripes shrink-0 rounded-bl-sm" />

          {/* 3x3 Grid */}
          <div className="flex-1 grid grid-cols-3 gap-1.5 p-2 bg-slate-950/80">
            {heatmap.cells.map((cell) => {
              const isSelected = selectedZone === cell.zone;
              return (
                <button
                  key={cell.zone}
                  type="button"
                  onClick={() => onSelectZone(isSelected ? null : cell.zone)}
                  style={getCellHeatStyle(cell, maxShots)}
                  className={`group relative rounded-xl p-3 text-left border transition-all min-h-[104px] flex flex-col justify-between ${
                    isSelected
                      ? 'border-emerald-400 ring-2 ring-emerald-400/50 scale-[1.01] z-10'
                      : 'border-slate-700/70 hover:border-slate-400'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-[11px] font-mono font-bold px-1.5 py-0.5 rounded bg-slate-950/75 text-slate-200 border border-slate-700/80">
                      #{cell.zone}
                    </span>
                    <span className="text-[10px] text-slate-300/90 font-medium truncate ml-1">
                      {cell.label}
                    </span>
                  </div>

                  <div className="my-1.5">
                    <div className="text-xl font-extrabold font-mono tracking-tight text-white leading-none">
                      {cell.shots > 0 ? `${cell.goal_pct.toFixed(0)}%` : '—'}
                    </div>
                    <div className="text-[11px] text-slate-200/90 mt-1 font-mono">
                      {cell.goals}G / {cell.shots}T
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-[10px] text-slate-300/90 border-t border-white/10 pt-1">
                    <span>Ataj: {cell.saves}</span>
                    <span>
                      P/A: {cell.posts}/{cell.misses}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Right Post */}
          <div className="w-2.5 goal-post-stripes shrink-0 rounded-br-sm" />
        </div>
      </div>

      {/* Legend & Totals */}
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
        <div className="flex items-center gap-3">
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-rose-500/80" />
            Alta eficacia (≥65% gol)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-amber-500/80" />
            Media (40–64%)
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-sm bg-sky-500/80" />
            Dominio arquero (&lt;40%)
          </span>
        </div>
        <div className="font-mono text-slate-300">
          Atajadas globales: <strong className="text-sky-300">{heatmap.overall_save_pct}%</strong>
          {heatmap.unassigned_zone_shots > 0 && (
            <span className="ml-2 text-slate-500">
              ({heatmap.unassigned_zone_shots} sin zona)
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
