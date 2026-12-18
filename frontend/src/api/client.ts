// RoadGuard AI — API client (same-origin in dev; configurable backend origin in production)

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/+$/, '');

export function apiUrl(path: string): string {
  return API_BASE_URL ? `${API_BASE_URL}${path}` : path;
}

import type {
  AnalysisJob, CalibPoint, Camera, CalibrationProfile, ConflictEvent,
  ConflictEventDetail, ConsistencyReport, Health, MemoryOverview, OverviewPayload,
  SeriesResponse, SettingsPayload, SystemMetrics, AnalyticsSummary, EventListResponse,
  TrackRecord, WsEventMsg, WsFrameMsg, WsProgressMsg,
} from './types';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(path), {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
    } catch { /* keep statusText */ }
    throw new ApiError(res.status, detail);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  // system
  health: () => req<Health>('/api/health'),
  metrics: () => req<SystemMetrics>('/api/system/metrics'),
  model: () => req<Record<string, unknown>>('/api/system/model'),

  // cameras
  cameras: () => req<Camera[]>('/api/cameras'),
  createCamera: (body: Partial<Camera>) =>
    req<Camera>('/api/cameras', { method: 'POST', body: JSON.stringify(body) }),
  updateCamera: (id: number, body: Partial<Camera>) =>
    req<Camera>(`/api/cameras/${id}`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteCamera: (id: number) => req<void>(`/api/cameras/${id}`, { method: 'DELETE' }),
  testCamera: (id: number) =>
    req<{ ok: boolean; detail: string; width?: number; height?: number; fps?: number }>(
      `/api/cameras/${id}/test`, { method: 'POST' }),
  detectBrowserFrame: async (blob: Blob) => {
    const form = new FormData(); form.append('file', blob, 'mobile-camera.jpg');
    const res = await fetch(apiUrl('/api/cameras/browser/detect'), { method: 'POST', body: form });
    if (!res.ok) { let detail=res.statusText; try { detail=(await res.json()).detail ?? detail; } catch { /* keep status */ } throw new ApiError(res.status, detail); }
    return res.json() as Promise<{detections:Array<{cls:string;conf:number;x1:number;y1:number;x2:number;y2:number}>;infer_ms:number;width:number;height:number}>;
  },

  // calibration
  profiles: () => req<CalibrationProfile[]>('/api/calibration/profiles'),
  createProfile: (body: { name: string; camera_id: number | null; points: CalibPoint[]; notes: string; image_width?: number; image_height?: number }) =>
    req<CalibrationProfile>('/api/calibration/profiles', { method: 'POST', body: JSON.stringify(body) }),
  updateProfile: (id: number, body: unknown) =>
    req<CalibrationProfile>(`/api/calibration/profiles/${id}/validate`, { method: 'PUT', body: JSON.stringify(body) }),
  deleteProfile: (id: number) => req<void>(`/api/calibration/profiles/${id}`, { method: 'DELETE' }),
  previewProfile: (body: unknown) =>
    req<{ validation: CalibrationProfile['validation']; homography: number[][] }>(
      '/api/calibration/preview', { method: 'POST', body: JSON.stringify(body) }),

  // analysis
  uploadVideo: async (file: File, onProgress?: (pct: number) => void) => {
    const form = new FormData();
    form.append('file', file);
    // XHR for upload progress (fetch has no upload progress events)
    return new Promise<{ path: string; filename: string; frames?: number; fps?: number;
                         width?: number; height?: number; duration_s?: number }>((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', apiUrl('/api/videos/upload'));
      xhr.upload.onprogress = (e) => { if (e.lengthComputable && onProgress) onProgress(e.loaded / e.total); };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) resolve(JSON.parse(xhr.responseText));
        else {
          let detail = xhr.statusText;
          try { detail = JSON.parse(xhr.responseText).detail; } catch { /* noop */ }
          reject(new ApiError(xhr.status, detail));
        }
      };
      xhr.onerror = () => reject(new ApiError(0, 'upload failed'));
      xhr.send(form);
    });
  },
  createJob: (body: { camera_id?: number; video_path?: string; label?: string; config?: Record<string, unknown> }) =>
    req<AnalysisJob>('/api/analysis/jobs', { method: 'POST', body: JSON.stringify(body) }),
  jobs: (status?: string) =>
    req<AnalysisJob[]>(`/api/analysis/jobs${status ? `?status=${status}` : ''}`),
  job: (id: string) => req<AnalysisJob>(`/api/analysis/jobs/${id}`),
  cancelJob: (id: string) => req<AnalysisJob>(`/api/analysis/jobs/${id}/cancel`, { method: 'POST' }),
  jobEvents: (id: string) => req<ConflictEvent[]>(`/api/analysis/jobs/${id}/events`),
  jobTracks: (id: string) => req<TrackRecord[]>(`/api/analysis/jobs/${id}/tracks`),
  jobFrame: (id: string) =>
    req<{ jpeg_b64: string; stats: Record<string, unknown> }>(`/api/analysis/jobs/${id}/frame`),
  liveJobs: () => req<Array<{ job_id: string; channel: string }>>('/api/analysis/live-jobs'),

  // events
  events: (params: Record<string, string | number | undefined> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') q.set(k, String(v)); });
    return req<EventListResponse>(`/api/events?${q.toString()}`);
  },
  event: (id: string) => req<ConflictEventDetail>(`/api/events/${id}`),
  setEventStatus: (id: string, status: string) =>
    req<ConflictEvent>(`/api/events/${id}/status?status=${status}`, { method: 'PATCH' }),
  eventsCsvUrl: (params: Record<string, string | number | undefined> = {}) => {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => { if (v !== undefined && v !== '') q.set(k, String(v)); });
    return apiUrl(`/api/export/events.csv?${q.toString()}`);
  },
  evidenceUrl: (id: string) => apiUrl(`/api/events/${id}/evidence`),
  thumbUrl: (id: string) => apiUrl(`/api/events/${id}/thumb`),

  // analytics
  summary: (days = 7, cameraId?: number) =>
    req<AnalyticsSummary>(`/api/analytics/summary?days=${days}${cameraId ? `&camera_id=${cameraId}` : ''}`),
  overview: () => req<OverviewPayload>('/api/analytics/overview'),
  series: (type: string, days = 7, cameraId?: number) =>
    req<SeriesResponse>(`/api/analytics/series?type=${type}&days=${days}${cameraId ? `&camera_id=${cameraId}` : ''}`),

  // settings
  settings: () => req<SettingsPayload>('/api/settings'),
  updateSettings: (body: Partial<SettingsPayload>) =>
    req<SettingsPayload>('/api/settings', { method: 'PUT', body: JSON.stringify(body) }),

  // memory
  memoryOverview: () => req<MemoryOverview>('/api/memory/overview'),
  memoryConsistency: () => req<ConsistencyReport>('/api/memory/consistency'),
  memoryAgents: () => req<Array<{ agent: string; task: string; status: string; last_activity: string }>>(
    '/api/memory/agents'),
  memorySession: () => req<{ raw?: string; id?: string }>('/api/memory/session/latest'),
  memoryFile: async (name: string) => {
    const res = await fetch(apiUrl(`/api/memory/files/${name}`));
    if (!res.ok) throw new ApiError(res.status, 'file not found');
    return res.text();
  },
  memoryFiles: () => req<Array<{ name: string; size: number; modified: string }>>('/api/memory/files'),
};

// ------------------------------------------------------------------ WebSocket
export function connectJobStream(
  jobId: string,
  handlers: {
    onFrame?: (m: WsFrameMsg) => void;
    onProgress?: (m: WsProgressMsg) => void;
    onEvent?: (m: WsEventMsg) => void;
    onStatus?: (s: 'open' | 'closed' | 'error') => void;
  },
): () => void {
  const wsBase = API_BASE_URL ? new URL(API_BASE_URL) : new URL(window.location.origin);
  wsBase.protocol = wsBase.protocol === 'https:' ? 'wss:' : 'ws:';
  const ws = new WebSocket(`${wsBase.origin}/api/ws/jobs/${jobId}`);
  let ping: number | undefined;
  ws.onopen = () => {
    handlers.onStatus?.('open');
    ping = window.setInterval(() => { if (ws.readyState === 1) ws.send('ping'); }, 20000);
  };
  ws.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data);
      if (msg.type === 'frame') handlers.onFrame?.(msg);
      else if (msg.type === 'progress') handlers.onProgress?.(msg);
      else if (msg.type === 'event') handlers.onEvent?.(msg);
    } catch { /* ignore malformed */ }
  };
  ws.onerror = () => handlers.onStatus?.('error');
  ws.onclose = () => {
    handlers.onStatus?.('closed');
    if (ping) window.clearInterval(ping);
  };
  return () => { if (ping) window.clearInterval(ping); ws.close(); };
}

export function jitter(): string {
  return new Date().toLocaleString();
}
