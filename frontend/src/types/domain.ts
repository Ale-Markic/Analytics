export type MatchSource = 'youtube' | 'drive' | 'upload';
export type MatchStatus = 'pending' | 'downloading' | 'segmenting' | 'ready' | 'error';
export type SegmentMode = 'halves' | '15min' | '30min';
export type TeamSide = 'home' | 'away';
export type SegmentStatus = 'pending_analysis' | 'imported';

export type GamePhase = 'ataque_posicional' | 'contraataque' | 'repliegue' | 'defensa';
export type EventCategory =
  | 'lanzamiento'
  | 'perdida'
  | 'sancion'
  | 'recuperacion'
  | 'cambio'
  | 'jugada_tactica';

export type PlayType =
  | 'cruce'
  | 'pivote'
  | 'extremo_izq'
  | 'extremo_der'
  | 'lanzamiento_exterior_9m'
  | 'penetracion_1v1'
  | 'contraataque_directo'
  | 'contraataque_segunda_oleada'
  | '7_metros'
  | 'arco_vacio'
  | 'otro';

export type ShotOrigin =
  | '6m_izq'
  | '6m_centro'
  | '6m_der'
  | '9m_izq'
  | '9m_centro'
  | '9m_der'
  | 'extremo_izq'
  | 'extremo_der'
  | '7m'
  | 'campo_propio';

export type EventOutcome = 'gol' | 'atajada' | 'palo' | 'afuera' | 'falta';
export type ConfidenceLevel = 'high' | 'medium' | 'low';

export interface Team {
  id: number;
  match_id: number;
  name: string;
  jersey_color: string;
  side: TeamSide;
}

export interface JobProgress {
  job_id: string;
  kind: string;
  match_id: number;
  segment_id: number | null;
  status: 'queued' | 'running' | 'completed' | 'failed';
  stage: string;
  progress: number;
  message: string;
  completed_items: number;
  total_items: number;
  error: string | null;
  updated_at: string;
}

export interface Match {
  id: number;
  title: string;
  source: MatchSource;
  source_url: string | null;
  original_video_path: string | null;
  duration_seconds: number | null;
  segment_mode: SegmentMode;
  status: MatchStatus;
  status_message: string | null;
  match_date: string;
  created_at: string;
  teams: Team[];
  segment_count: number;
  imported_segment_count: number;
  event_count: number;
  low_confidence_count: number;
  active_job: JobProgress | null;
}

export interface VideoSegment {
  id: number;
  match_id: number;
  segment_number: number;
  label: string;
  start_offset_seconds: number;
  end_offset_seconds: number;
  duration_seconds: number;
  file_path: string;
  file_exists: boolean;
  file_size_mb: number | null;
  status: SegmentStatus;
  segment_summary: string | null;
  event_count: number;
  low_confidence_count: number;
  clips_ready_count: number;
  clip_job: JobProgress | null;
  created_at: string;
}

export interface SegmentPrompt {
  segment_id: number;
  match_id: number;
  segment_label: string;
  file_path: string;
  prompt: string;
}

export interface SegmentImportResult {
  segment_id: number;
  match_id: number;
  segment_summary: string;
  imported_count: number;
  low_confidence_count: number;
  clip_job_id: string | null;
  message: string;
}

export interface MatchEvent {
  id: number;
  match_id: number;
  segment_id: number;
  team_id: number | null;
  team_name: string | null;
  team_side: TeamSide | null;
  team_color: string | null;
  player_id: number | null;
  player_number: number | null;
  timestamp_start: number;
  timestamp_end: number;
  timestamp_mmss: string;
  clip_path: string | null;
  clip_url: string | null;
  has_clip: boolean;
  phase: GamePhase;
  event_category: EventCategory;
  play_type: PlayType | null;
  shot_origin: ShotOrigin | null;
  goal_zone: number | null;
  outcome: EventOutcome | null;
  confidence: ConfidenceLevel;
  verified_by_human: boolean;
  ai_notes: string | null;
  extra_data: Record<string, unknown> | null;
  created_at: string;
}

export interface HeatmapCell {
  zone: number;
  row: number;
  col: number;
  label: string;
  shots: number;
  goals: number;
  saves: number;
  posts: number;
  misses: number;
  goal_pct: number;
  save_pct: number;
}

export interface GoalkeeperHeatmap {
  cells: HeatmapCell[];
  total_shots: number;
  total_goals: number;
  total_saves: number;
  total_posts: number;
  total_misses: number;
  unassigned_zone_shots: number;
  overall_goal_pct: number;
  overall_save_pct: number;
}

export interface PlayFrequencyItem {
  play_type: string;
  label: string;
  total_events: number;
  shots: number;
  goals: number;
  saves: number;
  turnovers: number;
  efficiency_pct: number;
  share_pct: number;
}

export interface PlayFrequencyTeamBreakdown {
  team_id: number | null;
  team_name: string;
  team_side: string | null;
  jersey_color: string | null;
  total_events: number;
  shots: number;
  goals: number;
  efficiency_pct: number;
  plays: PlayFrequencyItem[];
}

export interface PlayFrequency {
  total_events: number;
  ranking: PlayFrequencyItem[];
  by_team: PlayFrequencyTeamBreakdown[];
}

export interface ShotEfficiencyItem {
  shot_origin: string;
  label: string;
  shots: number;
  goals: number;
  saves: number;
  posts: number;
  misses: number;
  efficiency_pct: number;
}

export interface ShotEfficiency {
  total_shots: number;
  total_goals: number;
  overall_efficiency_pct: number;
  by_origin: ShotEfficiencyItem[];
}

export interface TacticalDashboard {
  match_id: number;
  summary: {
    total_events: number;
    total_shots: number;
    total_goals: number;
    total_saves: number;
    shot_efficiency_pct: number;
    verified_events: number;
    low_confidence_events: number;
  };
  goalkeeper_heatmap: GoalkeeperHeatmap;
  play_frequency: PlayFrequency;
  shot_efficiency: ShotEfficiency;
}

export type AppView = 'library' | 'analysis' | 'dashboard' | 'validation';

export const PLAY_TYPE_LABELS: Record<PlayType, string> = {
  cruce: 'Cruce',
  pivote: 'Pivote',
  extremo_izq: 'Extremo Izq.',
  extremo_der: 'Extremo Der.',
  lanzamiento_exterior_9m: 'Lanzamiento 9m',
  penetracion_1v1: 'Penetración 1v1',
  contraataque_directo: 'Contraataque directo',
  contraataque_segunda_oleada: '2.ª oleada',
  '7_metros': '7 metros',
  arco_vacio: 'Arco vacío',
  otro: 'Otro',
};

export const SHOT_ORIGIN_LABELS: Record<ShotOrigin, string> = {
  '6m_izq': '6m Izquierda',
  '6m_centro': '6m Centro',
  '6m_der': '6m Derecha',
  '9m_izq': '9m Izquierda',
  '9m_centro': '9m Centro',
  '9m_der': '9m Derecha',
  extremo_izq: 'Extremo Izq.',
  extremo_der: 'Extremo Der.',
  '7m': '7 metros',
  campo_propio: 'Campo propio',
};

export const OUTCOME_LABELS: Record<EventOutcome, string> = {
  gol: 'Gol',
  atajada: 'Atajada',
  palo: 'Palo',
  afuera: 'Afuera',
  falta: 'Falta',
};

export const GOAL_ZONE_LABELS: Record<number, string> = {
  1: 'Arriba-Izq',
  2: 'Arriba-Centro',
  3: 'Arriba-Der',
  4: 'Medio-Izq',
  5: 'Medio-Centro',
  6: 'Medio-Der',
  7: 'Abajo-Izq',
  8: 'Abajo-Centro',
  9: 'Abajo-Der',
};

export const SEGMENT_MODE_LABELS: Record<SegmentMode, string> = {
  halves: '2 Tiempos (1.er y 2.do)',
  '15min': 'Bloques de 15 min',
  '30min': 'Bloques de 30 min',
};

export function formatMMSS(seconds: number | null | undefined): string {
  if (seconds == null || Number.isNaN(seconds)) return '--:--';
  const total = Math.max(0, Math.round(seconds));
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function resolveJerseySwatch(colorText: string | null | undefined): string {
  const c = (colorText || '').toLowerCase();
  if (c.includes('rojo') || c.includes('red') || c.includes('bordo')) return '#ef4444';
  if (c.includes('celeste') || c.includes('sky')) return '#38bdf8';
  if (c.includes('azul') || c.includes('blue') || c.includes('marino')) return '#2563eb';
  if (c.includes('verde') || c.includes('green')) return '#22c55e';
  if (c.includes('amarillo') || c.includes('yellow') || c.includes('oro')) return '#eab308';
  if (c.includes('naranja') || c.includes('orange')) return '#f97316';
  if (c.includes('violeta') || c.includes('morado') || c.includes('purple')) return '#a855f7';
  if (c.includes('negro') || c.includes('black')) return '#1e293b';
  if (c.includes('blanco') || c.includes('white')) return '#f8fafc';
  if (c.includes('gris') || c.includes('gray')) return '#94a3b8';
  if (c.includes('rosa') || c.includes('pink')) return '#ec4899';
  return '#10b981';
}
