import type {
  EventOutcome,
  JobProgress,
  Match,
  MatchEvent,
  PlayType,
  SegmentImportResult,
  SegmentMode,
  SegmentPrompt,
  ShotOrigin,
  TacticalDashboard,
  VideoSegment,
} from '../types/domain';

export class ApiError extends Error {
  status: number;
  details: string[];

  constructor(message: string, status: number, details: string[] = []) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.details = details;
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.detail && typeof body.detail === 'object') {
      return new ApiError(
        body.detail.message || `Error HTTP ${res.status}`,
        res.status,
        Array.isArray(body.detail.errors) ? body.detail.errors : [],
      );
    }
    if (typeof body?.detail === 'string') {
      return new ApiError(body.detail, res.status);
    }
  } catch {
    // ignore JSON parse errors
  }
  return new ApiError(`Error HTTP ${res.status}`, res.status);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    throw await parseError(res);
  }
  return (await res.json()) as T;
}

export const api = {
  // Matches
  listMatches(): Promise<Match[]> {
    return request<Match[]>('/api/matches');
  },

  getMatch(matchId: number): Promise<Match> {
    return request<Match>(`/api/matches/${matchId}`);
  },

  getMatchProgress(matchId: number): Promise<JobProgress | null> {
    return request<JobProgress | null>(`/api/matches/${matchId}/progress`);
  },

  deleteMatch(matchId: number): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>(`/api/matches/${matchId}`, { method: 'DELETE' });
  },

  createMatchFromUrl(payload: {
    title: string;
    url: string;
    home_team_name: string;
    home_jersey_color: string;
    away_team_name: string;
    away_jersey_color: string;
    segment_mode: SegmentMode;
  }): Promise<{ match: Match; job_id: string }> {
    return request<{ match: Match; job_id: string }>('/api/matches/from-url', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  uploadMatchVideo(
    payload: {
      file: File;
      title: string;
      home_team_name: string;
      home_jersey_color: string;
      away_team_name: string;
      away_jersey_color: string;
      segment_mode: SegmentMode;
    },
    onUploadProgress?: (pct: number) => void,
  ): Promise<{ match: Match; job_id: string }> {
    return new Promise((resolve, reject) => {
      const form = new FormData();
      form.append('file', payload.file);
      form.append('title', payload.title);
      form.append('home_team_name', payload.home_team_name);
      form.append('home_jersey_color', payload.home_jersey_color);
      form.append('away_team_name', payload.away_team_name);
      form.append('away_jersey_color', payload.away_jersey_color);
      form.append('segment_mode', payload.segment_mode);

      const xhr = new XMLHttpRequest();
      xhr.open('POST', '/api/matches/upload');
      xhr.upload.onprogress = (ev) => {
        if (ev.lengthComputable && onUploadProgress) {
          onUploadProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = () => {
        try {
          const data = JSON.parse(xhr.responseText);
          if (xhr.status >= 200 && xhr.status < 300) {
            resolve(data);
          } else {
            reject(new ApiError(data?.detail || `Error HTTP ${xhr.status}`, xhr.status));
          }
        } catch {
          reject(new ApiError(`Error HTTP ${xhr.status}`, xhr.status));
        }
      };
      xhr.onerror = () => reject(new ApiError('Error de red al subir el video.', 0));
      xhr.send(form);
    });
  },

  // Segments
  listSegments(matchId: number): Promise<VideoSegment[]> {
    return request<VideoSegment[]>(`/api/matches/${matchId}/segments`);
  },

  getSegmentPrompt(segmentId: number): Promise<SegmentPrompt> {
    return request<SegmentPrompt>(`/api/segments/${segmentId}/prompt`);
  },

  openSegmentFolder(segmentId: number): Promise<{ ok: boolean; opened_path: string }> {
    return request<{ ok: boolean; opened_path: string }>(
      `/api/segments/${segmentId}/open-folder`,
      { method: 'POST' },
    );
  },

  getSegmentMockJson(segmentId: number): Promise<{ segment_id: number; raw_json: string }> {
    return request<{ segment_id: number; raw_json: string }>(
      `/api/segments/${segmentId}/mock-json`,
    );
  },

  importSegmentJson(
    segmentId: number,
    rawJson: string,
    replaceExisting = true,
  ): Promise<SegmentImportResult> {
    return request<SegmentImportResult>(`/api/segments/${segmentId}/import`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_json: rawJson, replace_existing: replaceExisting }),
    });
  },

  importSegmentMock(segmentId: number): Promise<SegmentImportResult> {
    return request<SegmentImportResult>(`/api/segments/${segmentId}/import-mock`, {
      method: 'POST',
    });
  },

  getSegmentClipsProgress(segmentId: number): Promise<JobProgress | null> {
    return request<JobProgress | null>(`/api/segments/${segmentId}/clips-progress`);
  },

  // Events
  listEvents(filters: {
    match_id: number;
    segment_id?: number;
    team_id?: number | null;
    play_type?: string | null;
    shot_origin?: string | null;
    goal_zone?: number | null;
    outcome?: string | null;
    only_low_confidence?: boolean;
    verified_by_human?: boolean;
  }): Promise<MatchEvent[]> {
    const params = new URLSearchParams();
    params.set('match_id', String(filters.match_id));
    if (filters.segment_id != null) params.set('segment_id', String(filters.segment_id));
    if (filters.team_id != null) params.set('team_id', String(filters.team_id));
    if (filters.play_type) params.set('play_type', filters.play_type);
    if (filters.shot_origin) params.set('shot_origin', filters.shot_origin);
    if (filters.goal_zone != null) params.set('goal_zone', String(filters.goal_zone));
    if (filters.outcome) params.set('outcome', filters.outcome);
    if (filters.only_low_confidence) params.set('only_low_confidence', 'true');
    if (filters.verified_by_human != null) {
      params.set('verified_by_human', String(filters.verified_by_human));
    }
    return request<MatchEvent[]>(`/api/events?${params.toString()}`);
  },

  updateEvent(
    eventId: number,
    payload: {
      goal_zone?: number | null;
      clear_goal_zone?: boolean;
      outcome?: EventOutcome | null;
      clear_outcome?: boolean;
      play_type?: PlayType | null;
      shot_origin?: ShotOrigin | null;
      player_number?: number | null;
      confidence?: 'high' | 'medium' | 'low';
      verified_by_human?: boolean;
      ai_notes?: string;
    },
  ): Promise<MatchEvent> {
    return request<MatchEvent>(`/api/events/${eventId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
  },

  deleteEvent(eventId: number): Promise<{ ok: boolean }> {
    return request<{ ok: boolean }>(`/api/events/${eventId}`, { method: 'DELETE' });
  },

  // Analytics
  getTacticalDashboard(
    matchId: number,
    filters?: {
      team_id?: number | null;
      play_type?: string | null;
      shot_origin?: string | null;
      outcome?: string | null;
      verified_only?: boolean;
    },
  ): Promise<TacticalDashboard> {
    const params = new URLSearchParams();
    if (filters?.team_id != null) params.set('team_id', String(filters.team_id));
    if (filters?.play_type) params.set('play_type', filters.play_type);
    if (filters?.shot_origin) params.set('shot_origin', filters.shot_origin);
    if (filters?.outcome) params.set('outcome', filters.outcome);
    if (filters?.verified_only) params.set('verified_only', 'true');
    const qs = params.toString();
    return request<TacticalDashboard>(
      `/api/analytics/matches/${matchId}/dashboard${qs ? `?${qs}` : ''}`,
    );
  },
};
