import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ShotEfficiency } from '../../types/domain';

interface ShotEfficiencyChartProps {
  data: ShotEfficiency;
}

export const ShotEfficiencyChart: React.FC<ShotEfficiencyChartProps> = ({ data }) => {
  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 flex flex-col gap-4">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold text-slate-100">
            Efectividad por Zona de Lanzamiento
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">
            Comparativa de lanzamientos vs. goles según origen en cancha
          </p>
        </div>
        <span className="px-2.5 py-1 rounded-lg bg-slate-950 border border-slate-800 text-xs font-mono text-emerald-300">
          Global: {data.overall_efficiency_pct}%
        </span>
      </div>

      {data.by_origin.length === 0 ? (
        <div className="h-56 flex items-center justify-center text-xs text-slate-500">
          Sin lanzamientos registrados para estos filtros.
        </div>
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.by_origin} margin={{ top: 8, right: 12, left: -14, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" vertical={false} />
              <XAxis
                dataKey="label"
                stroke="#64748b"
                tick={{ fill: '#cbd5e1', fontSize: 10 }}
                angle={-22}
                textAnchor="end"
                interval={0}
              />
              <YAxis stroke="#64748b" tick={{ fill: '#94a3b8', fontSize: 11 }} allowDecimals={false} />
              <Tooltip
                cursor={{ fill: 'rgba(148, 163, 184, 0.08)' }}
                contentStyle={{
                  backgroundColor: '#0f172a',
                  borderColor: '#334155',
                  borderRadius: '0.75rem',
                  fontSize: '12px',
                  color: '#f8fafc',
                }}
              />
              <Bar dataKey="shots" name="Tiros" fill="#6366f1" radius={[6, 6, 0, 0]} />
              <Bar dataKey="goals" name="Goles" fill="#10b981" radius={[6, 6, 0, 0]} />
              <Bar dataKey="saves" name="Atajadas" fill="#38bdf8" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
};
