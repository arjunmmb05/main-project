export type UserRole = 'ADMINISTRATOR' | 'INVIGILATOR' | 'AUTHORIZED_STAFF';

export interface User {
  user_id: number;
  name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
}

export interface Exam {
  exam_id: number;
  hall: string;
  exam_name: string;
  start_time: string;
  end_time: string;
  status: 'Scheduled' | 'Ready' | 'Monitoring' | 'Completed' | 'Interrupted';
  assigned_invigilators: number[];
  camera_count: number;
  desk_count: number;
  alert_count: number;
}

export interface Camera {
  camera_id: number;
  exam_id: number | null;
  hall: string;
  camera_name: string;
  stream_url_masked: string;
  connection_status: 'CONNECTED' | 'DISCONNECTED' | 'ERROR';
  current_fps: number;
  resolution: string;
  roi_configured: boolean;
  desk_count: number;
}

export interface DeskStatus {
  desk_id: string;
  risk_state: 'NORMAL' | 'ELEVATED' | 'ALERT';
  risk_score: number;
  latest_event: string;
  last_activity: string;
}

export interface EventAlert {
  event_id: number;
  exam_id: number;
  exam_name?: string;
  camera_id: number;
  camera_name?: string;
  desk_id: string;
  event_type: string;
  risk_score: number;
  timestamp: string;
  reviewed_status: 'PENDING_REVIEW' | 'REVIEWED' | 'DISMISSED';
  reviewed_by?: number | null;
  reviewer_name?: string | null;
  review_notes?: string | null;
  signals: string[];
  snapshot_path?: string | null;
  clip_path?: string | null;
}

export interface EvidenceItem {
  evidence_id: number;
  event_id: number;
  evidence_type: 'SNAPSHOT' | 'VIDEO_CLIP';
  file_name: string;
  created_at: string;
  desk_id: string;
  event_type: string;
  risk_score: number;
  exam_name: string;
  camera_name: string;
}

export interface SystemHealth {
  status: string;
  uptime_seconds: number;
  cpu_usage_percent: number;
  memory: {
    total_mb: number;
    used_mb: number;
    percent: number;
  };
  active_threads: number;
  connected_cameras: number;
  active_workers: number;
  active_inference_pipelines: number;
  timestamp: string;
}

export interface SystemLogItem {
  log_id: number;
  timestamp: string;
  component: string;
  level: 'INFO' | 'WARNING' | 'ERROR' | 'DEBUG';
  message: string;
  fps: number | null;
  latency_ms: number | null;
}
