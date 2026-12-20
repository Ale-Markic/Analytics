import React from 'react';
import { GOAL_ZONE_LABELS } from '../../types/domain';

interface GoalZonePicker3x3Props {
  value: number | null;
  onChange: (zone: number | null) => void;
}

const ZONES = [1, 2, 3, 4, 5, 6, 7, 8, 9];

export const GoalZonePicker3x3: React.FC<GoalZonePicker3x3Props> = ({ value, onChange }) => {
  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
          Cuadrante del Arco (Teclas 1–9)
        </span>
        <button
          type="button"
          onClick={() => onChange(null)}
          className={`text-[11px] px-2 py-0.5 rounded border transition ${
            value === null
              ? 'bg-slate-700 text-slate-100 border-slate-500'
              : 'bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200'
          }`}
        >
          Sin zona (Null)
        </button>
      </div>

      <div className="rounded-t-xl bg-slate-950 border border-slate-800 pt-2 px-2 pb-1">
        <div className="h-2 w-full goal-post-stripes rounded-t-sm" />
        <div className="flex">
          <div className="w-2 goal-post-stripes shrink-0" />
          <div className="flex-1 grid grid-cols-3 gap-1.5 p-1.5">
            {ZONES.map((zone) => {
              const selected = value === zone;
              return (
                <button
                  key={zone}
                  type="button"
                  onClick={() => onChange(zone)}
                  className={`rounded-xl py-4 px-2 flex flex-col items-center justify-center border transition-all ${
                    selected
                      ? 'bg-emerald-500/25 border-emerald-400 text-emerald-100 ring-2 ring-emerald-400/40 shadow-lg shadow-emerald-500/15'
                      : 'bg-slate-900/90 border-slate-800 text-slate-300 hover:bg-slate-800 hover:border-slate-600'
                  }`}
                >
                  <span className="text-xl font-extrabold font-mono leading-none">{zone}</span>
                  <span className="text-[10px] mt-1.5 text-slate-400 font-medium text-center leading-tight">
                    {GOAL_ZONE_LABELS[zone]}
                  </span>
                </button>
              );
            })}
          </div>
          <div className="w-2 goal-post-stripes shrink-0" />
        </div>
      </div>
    </div>
  );
};
