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
import type { PlayFrequency } from '../../types/domain';
import { resolveJerseySwatch } from '../../types/domain';

interface PlayFrequencyChartProps {
  data: PlayFrequency;
}

export const PlayFrequencyChart: React.FC<PlayFrequencyChartProps> = ({ data }) => {
  return (
    <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 flex flex-col gap-4">
      <div>
        <h3 className="text-sm font-bold text-slate-100">
          Ranking de Jugadas y Efectividad
        </h3>
        <p className="text-xs text-slate-400 mt-0.5">
          Frecuencia total, goles convertidos y % de eficacia por patrón táctico
        </p>
      </div>

      {data.ranking.length === 0 ? (
        <div className="h-56 flex items-center justify-center text-xs text-slate-500">
          Sin datos de jugadas para los filtros seleccionados.
        </div>
      ) : (
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data.ranking}
              layout="vertical"
              margin={{ top: 4, right: 20, left: 10, bottom: 4 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" horizontal={false} />
              <XAxis type="number" stroke="#64748b" tick={{ fill: '#94a3b8', fontSize: 11 }} />
              <YAxis
                type="category"
                dataKey="label"
                width={130}
                stroke="#64748b"
                tick={{ fill: '#e2e8f0', fontSize: 11 }}
              />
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
              <Bar dataKey="total_events" name="Total jugadas" fill="#38bdf8" radius={[0, 6, 6, 0]} barSize={14} />
              <Bar dataKey="goals" name="Goles" fill="#10b981" radius={[0, 6, 6, 0]} barSize={14} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Compact Team Breakdown */}
      {data.by_team.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-2 border-t border-slate-800/80">
          {data.by_team.map((team) => (
            <div
              key={String(team.team_id ?? team.team_name)}
              className="rounded-xl bg-slate-950/70 border border-slate-800 px-3.5 py-2.5 flex items-center justify-between gap-2"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span
                  className="w-3 h-3 rounded-full shrink-0"
                  style={{ backgroundColor: resolveJerseySwatch(team.jersey_color) }}
                />
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-slate-100 truncate">{team.team_name}</p>
                  <p className="text-[11px] text-slate-400 font-mono">
                    {team.goals}G / {team.shots}T ({team.total_events} ev.)
                  </p>
                </div>
              </div>
              <span className="text-sm font-extrabold font-mono text-emerald-400">
                {team.efficiency_pct}%
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
