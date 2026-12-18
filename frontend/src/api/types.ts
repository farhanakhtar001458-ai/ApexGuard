// RoadGuard AI — API types (mirror of roadguard/schemas.py — keep in sync!)

export type RoadUserClass =
  | 'person' | 'bicycle' | 'car' | 'motorcycle' | 'bus' | 'truck'
  | 'auto_rickshaw' | 'e_rickshaw';

export type RiskCategory = 'LOW' | 'MEDIUM' | 'HIGH';
export type CameraStatus = 'unknown' | 'online' | 'offline' | 'error';
export type CameraSourceType = 'file' | 'rtsp' | 'webcam';
export type JobStatus = 'queued' | 'running' | 'completed' | 'failed' | 'cancelled';
export type EventStatus = 'open' | 'reviewed' | 'dismissed';
export type CalibrationStatus = 'draft' | 'valid' | 'invalid';

export interface Camera {
  id: number; name: string; source_type: CameraSourceType; source_uri: string;
  location: string; description: string; calibration_profile_id: number | null;
  enabled: boolean; conf_threshold: number | null; status: CameraStatus;
  status_detail: string; last_seen: string | null; created_at: string; updated_at: string;
}

export interface CalibPoint { px: number; py: number; x: number; y: number }

export interface CalibrationValidation {
  status: CalibrationStatus; mean_residual_m: number | null; max_residual_m: number | null;
  residuals_m: number[]; notes: string;
}

export interface CalibrationProfile {
  id: number; name: string; camera_id: number | null; status: CalibrationStatus;
  points: CalibPoint[]; homography: number[][] | null;
  validation: CalibrationValidation; notes: string;
  created_at: string; updated_at: string;
}

export interface RiskBreakdown {
  total: number; category: RiskCategory;
  ttc_points: number; pet_points: number; distance_points: number; rel_speed_points: number;
  weights: Record<string, number>; confidence: number; factors: string[];
}

export interface EventMetrics {
  min_ttc_s: number | null; min_pet_s: number | null; min_distance_m: number | null;
  max_rel_speed_kmh: number | null; conflict_point: [number, number] | null;
}

export interface EventTrackInfo {
  track_id: number; cls: string; role: string; samples: number;
  speed_kmh_end: number | null;
}

export interface ConflictEvent {
  id: string; camera_id: number | null; job_id: string | null;
  started_at: string; ended_at: string | null;
  tracks: EventTrackInfo[]; metrics: EventMetrics; risk: RiskBreakdown;
  status: EventStatus; evidence_available: boolean;
  frame_start: number; frame_end: number; created_at: string;
}

export interface TrajPoint { track_id: number; t: number; x: number; y: number; px: number; py: number }

export interface ConflictEventDetail extends ConflictEvent {
  trajectory: TrajPoint[]; explanation: string[];
}

export interface EventListResponse { items: ConflictEvent[]; total: number; page: number; page_size: number }

export interface AnalysisJob {
  id: string; camera_id: number | null; source: string; label: string;
  status: JobStatus; progress: number; frames_total: number; frames_done: number;
  fps_processing: number | null; detections_total: number; tracks_total: number;
  events_total: number; error: string; created_at: string;
  started_at: string | null; finished_at: string | null;
  result?: Record<string, unknown> | null;
}

export interface Health {
  status: string; version: string; uptime_s: number; detector_loaded: boolean;
  detector_detail: string; db_ok: boolean; time: string;
}

export interface SystemMetrics {
  cpu_percent: number; cpu_count: number; mem_percent: number;
  mem_used_gb: number; mem_total_gb: number; disk_used_gb: number; disk_total_gb: number;
  process_rss_mb: number; process_cpu_percent: number;
  gpu: { name: string; util_percent: number; mem_used_mb: number; mem_total_mb: number } | null;
  db_size_mb: number; active_jobs: number; live_streams: number;
}

export interface AnalyticsSummary {
  events_total: number; events_high: number; events_medium: number; events_low: number;
  avg_risk: number; min_ttc_observed: number | null; min_pet_observed: number | null;
  cameras_active: number; road_users_current: number; avg_speed_kmh: number;
  period_start: string | null; period_end: string | null;
}

export interface SeriesPoint { bucket: string; value: number }
export interface SeriesResponse { series: string; unit: string; points: SeriesPoint[] }

export interface OverviewPayload {
  system: { cameras_total: number; cameras_online: number; jobs_running: number; processing_fps: number | null };
  traffic: { road_users_current: number; avg_speed_kmh: number; frames_processed_7d: number;
             activity_trend: SeriesPoint[] };
  risk: { high_risk_24h: number; events_7d: number; distribution: SeriesPoint[]; avg_risk_7d: number };
  recent_events: Array<{
    id: string; started_at: string; camera_id: number | null; classes: string[];
    risk: RiskBreakdown; metrics: Partial<EventMetrics>; status: EventStatus;
  }>;
  recent_jobs: Array<{ id: string; label: string; status: JobStatus; progress: number;
                       events: number; created_at: string }>;
  camera_availability: Array<{ id: number; name: string; status: CameraStatus;
                               enabled: boolean; detail: string }>;
  generated_at: string;
}

export interface SettingsPayload {
  risk_weights: Record<string, number>; ttc_threshold_s: number; pet_threshold_s: number;
  risk_categories: Record<string, number>; det_conf_threshold: number; det_iou_threshold: number;
  upload_retention_days: number; evidence_retention_days: number; events_retention_days: number;
  baseline_classes: string[]; supported_classes: string[]; model_file: string; model_status: string;
}

export interface ModuleProgress {
  module: string; agent: string; status: string; pct: number; updated: string;
}

export interface MemoryOverview {
  overall_pct: number; phase: string; last_checkpoint: string; last_session: string;
  modules: ModuleProgress[]; completed_count: number; pending_count: number; open_bugs: number;
}

export interface ConsistencyCheck { name: string; ok: boolean; detail: string }
export interface ConsistencyReport {
  checked_at: string; ok: boolean; checks: ConsistencyCheck[]; score: number;
}

export interface TrackRecord {
  track_id: number; cls: string; t_start: number; t_end: number;
  samples: number; median_speed_kmh: number | null; max_speed_kmh: number | null;
}

// live WebSocket messages
export interface WsFrameMsg {
  type: 'frame'; channel: string; ts: number; jpeg_b64: string;
  overlay: {
    frame_idx: number; t: number;
    tracks: Array<{ track_id: number; cls: string; conf: number; bbox: number[];
                    speed_kmh: number | null; world: number[] | null }>;
    hud: Record<string, unknown>;
    events: Array<{ risk_category: RiskCategory; risk_total: number; min_ttc_s: number | null }>;
    conflicts_px: Array<{ px: number; py: number; risk_category: RiskCategory; ttc_s: number | null }>;
  };
}
export interface WsProgressMsg { type: 'progress'; channel: string; ts: number; stats: Record<string, unknown> }
export interface WsEventMsg { type: 'event'; channel: string; ts: number; event: ConflictEvent }
