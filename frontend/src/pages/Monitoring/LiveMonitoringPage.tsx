import React, { useState, useEffect, useRef } from 'react';
import {
  Video,
  Layers,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Play,
  Square,
  Clock,
  Eye,
  FileCheck,
  RefreshCw,
  Maximize2,
  Upload,
  Film,
  Monitor
} from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { StatusBadge } from '../../components/StatusBadge';
import { RiskMeter } from '../../components/RiskMeter';
import { EventAlert, DeskStatus, Exam, Camera } from '../../types';
import { VisionInspectorModal } from './VisionInspectorModal';

export const LiveMonitoringPage: React.FC = () => {
  const { user, token, hasRole } = useAuth();
  const isInvigilator = user?.role === 'INVIGILATOR';

  const [monitoringInfo, setMonitoringInfo] = useState<any>(null);
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [selectedCameraId, setSelectedCameraId] = useState<number | null>(null);
  const [desks, setDesks] = useState<DeskStatus[]>([]);
  const [alerts, setAlerts] = useState<EventAlert[]>([]);
  const [selectedAlert, setSelectedAlert] = useState<EventAlert | null>(null);
  const [selectedDeskId, setSelectedDeskId] = useState<string | null>(null);
  const [showOverlays, setShowOverlays] = useState<boolean>(true);
  const [reviewModalOpen, setReviewModalOpen] = useState<boolean>(false);
  const [dismissModalOpen, setDismissModalOpen] = useState<boolean>(false);
  const [reviewNotes, setReviewNotes] = useState<string>('');
  const [dismissReason, setDismissReason] = useState<string>('');
  const [actionError, setActionError] = useState<string | null>(null);
  const [inspectorModalOpen, setInspectorModalOpen] = useState<boolean>(false);

  // Source Switcher & Video Upload States
  const [sourceModalOpen, setSourceModalOpen] = useState<boolean>(false);
  const [switchingSource, setSwitchingSource] = useState<boolean>(false);
  const [uploadVideoFile, setUploadVideoFile] = useState<File | null>(null);
  const [uploadVideoName, setUploadVideoName] = useState<string>('');
  const [uploadVideoHall, setUploadVideoHall] = useState<string>('Examination Hall A-101');
  const [uploadVideoProgress, setUploadVideoProgress] = useState<number>(0);
  const [uploadingExamVideo, setUploadingExamVideo] = useState<boolean>(false);
  const [sourceFeedbackMsg, setSourceFeedbackMsg] = useState<string | null>(null);
  const [sourceFeedbackErr, setSourceFeedbackErr] = useState<string | null>(null);
  const liveFileInputRef = useRef<HTMLInputElement>(null);

  // Real-time telemetry via WebSocket
  const [liveFps, setLiveFps] = useState<number>(24.5);
  const [liveLatency, setLiveLatency] = useState<number>(28.2);

  // Fetch initial monitoring status
  const fetchStatus = async () => {
    try {
      const res = await api.get('/monitoring/status');
      setMonitoringInfo(res.data);
      if (res.data.cameras && res.data.cameras.length > 0) {
        setCameras(res.data.cameras);
        if (!selectedCameraId) {
          setSelectedCameraId(res.data.cameras[0].camera_id);
        }
      }
    } catch (e) {
      console.error('Failed to fetch monitoring status', e);
    }
  };

  // Fetch desks for selected camera
  const fetchDesks = async (camId: number) => {
    try {
      const res = await api.get(`/monitoring/desks?camera_id=${camId}`);
      setDesks(res.data);
    } catch (e) {
      console.error('Failed to fetch desks', e);
    }
  };

  // Fetch active alerts
  const fetchAlerts = async () => {
    try {
      const res = await api.get('/events?limit=15');
      setAlerts(res.data.items || []);
      if (!selectedAlert && res.data.items && res.data.items.length > 0) {
        setSelectedAlert(res.data.items[0]);
      }
    } catch (e) {
      console.error('Failed to fetch alerts', e);
    }
  };

  useEffect(() => {
    fetchStatus();
    fetchAlerts();
    const alertInterval = setInterval(fetchAlerts, 4000);
    return () => clearInterval(alertInterval);
  }, []);

  useEffect(() => {
    if (selectedCameraId) {
      fetchDesks(selectedCameraId);
      const deskInterval = setInterval(() => fetchDesks(selectedCameraId), 3000);
      return () => clearInterval(deskInterval);
    }
  }, [selectedCameraId]);

  // Connect to Monitoring WebSocket for real-time updates
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.hostname}:8000/ws/monitoring`;
    let ws: WebSocket | null = null;

    try {
      ws = new WebSocket(wsUrl);
      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === 'MONITORING_UPDATE') {
            if (payload.fps) setLiveFps(payload.fps);
            if (payload.latency_ms) setLiveLatency(payload.latency_ms);
            if (payload.desk_states && selectedCameraId === payload.camera_id) {
              setDesks((prevDesks) =>
                prevDesks.map((d) => {
                  const state = payload.desk_states[d.desk_id];
                  const score = payload.desk_scores ? payload.desk_scores[d.desk_id] : d.risk_score;
                  return state ? { ...d, risk_state: state, risk_score: score ?? d.risk_score } : d;
                })
              );
            }
          }
        } catch (e) {}
      };
    } catch (e) {}

    return () => {
      if (ws) ws.close();
    };
  }, [selectedCameraId]);

  // Connect to Alert WebSocket for instantaneous alert notifications
  useEffect(() => {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const alertWsUrl = `${protocol}//${window.location.hostname}:8000/ws/alerts`;
    let ws: WebSocket | null = null;

    try {
      ws = new WebSocket(alertWsUrl);
      ws.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data);
          if (payload.type === 'NEW_ALERT') {
            setAlerts((prev) => [payload, ...prev.filter((a) => a.event_id !== payload.event_id)]);
            setSelectedAlert(payload);
          }
        } catch (e) {}
      };
    } catch (e) {}

    return () => {
      if (ws) ws.close();
    };
  }, []);

  const handleReviewSubmit = async () => {
    if (!selectedAlert) return;
    setActionError(null);
    try {
      await api.post(`/events/${selectedAlert.event_id}/review`, { notes: reviewNotes });
      setReviewModalOpen(false);
      setReviewNotes('');
      fetchAlerts();
    } catch (err: any) {
      setActionError(err.response?.data?.detail || 'Failed to submit review');
    }
  };

  const handleDismissSubmit = async () => {
    if (!selectedAlert) return;
    if (!dismissReason.trim()) {
      setActionError('Dismissal reason is required.');
      return;
    }
    setActionError(null);
    try {
      await api.post(`/events/${selectedAlert.event_id}/dismiss`, { reason: dismissReason });
      setDismissModalOpen(false);
      setDismissReason('');
      fetchAlerts();
    } catch (err: any) {
      setActionError(err.response?.data?.detail || 'Failed to dismiss alert');
    }
  };

  const handleSwitchCurrentFeed = async (sourceType: 'webcam' | 'demo') => {
    if (!selectedCameraId) return;
    setSwitchingSource(true);
    setSourceFeedbackErr(null);
    setSourceFeedbackMsg(null);
    try {
      await api.put(`/cameras/${selectedCameraId}/switch-source`, {
        source_type: sourceType
      });
      setSourceFeedbackMsg(`Camera source updated to ${sourceType === 'webcam' ? 'Local Device Webcam (0)' : 'Demo Examination Video'}.`);
      await fetchStatus();
      await fetchDesks(selectedCameraId);
    } catch (err: any) {
      setSourceFeedbackErr(err.response?.data?.detail || 'Failed to switch camera stream.');
    } finally {
      setSwitchingSource(false);
    }
  };

  const handleLiveFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setUploadVideoFile(file);
      if (!uploadVideoName) {
        const cleanName = file.name.replace(/\.[^/.]+$/, '').replace(/[_-]/g, ' ');
        setUploadVideoName(`Recorded Exam - ${cleanName}`);
      }
    }
  };

  const handleUploadExamVideoLive = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadVideoFile) {
      setSourceFeedbackErr('Please select a video file to upload.');
      return;
    }

    setUploadingExamVideo(true);
    setUploadVideoProgress(15);
    setSourceFeedbackErr(null);
    setSourceFeedbackMsg(null);

    try {
      const formData = new FormData();
      formData.append('file', uploadVideoFile);
      formData.append('camera_name', uploadVideoName || uploadVideoFile.name);
      formData.append('hall', uploadVideoHall);
      if (monitoringInfo?.exam?.exam_id) {
        formData.append('exam_id', String(monitoringInfo.exam.exam_id));
      }

      const res = await api.post('/cameras/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const percent = Math.round((progressEvent.loaded * 90) / progressEvent.total);
            setUploadVideoProgress(percent);
          }
        }
      });

      setUploadVideoProgress(100);
      setUploadVideoFile(null);
      setUploadVideoName('');
      setSourceFeedbackMsg(`Video "${res.data.camera_name}" uploaded and monitoring stream configured with 6 desks.`);
      await fetchStatus();
      setSelectedCameraId(res.data.camera_id);
      await fetchDesks(res.data.camera_id);
      setTimeout(() => setSourceModalOpen(false), 1200);
    } catch (err: any) {
      setSourceFeedbackErr(err.response?.data?.detail || 'Video upload failed. Check format (.mp4, .avi, .mov).');
    } finally {
      setUploadingExamVideo(false);
      setUploadVideoProgress(0);
    }
  };

  const handleToggleMonitoring = async () => {
    try {
      const isCurrentlyMonitoring = monitoringInfo?.exam?.status === 'Monitoring';
      const endpoint = isCurrentlyMonitoring ? '/monitoring/stop' : '/monitoring/start';
      await api.post(endpoint, { exam_id: monitoringInfo?.exam?.exam_id });
      await fetchStatus();
      if (selectedCameraId) await fetchDesks(selectedCameraId);
    } catch (err: any) {
      console.error('Failed to toggle monitoring', err);
    }
  };

  const currentCam = cameras.find((c) => c.camera_id === selectedCameraId);

  return (
    <div className="space-y-5">
      {/* SECTION A: MONITORING HEADER */}
      <div className="bg-surface rounded border border-border p-4 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-status-success animate-pulse" />
            <h1 className="text-base font-bold text-text-primary tracking-tight">
              {monitoringInfo?.exam?.exam_name || 'Active Examination Hall Session'}
            </h1>
          </div>
          <div className="text-xs text-text-secondary mt-1 flex items-center gap-3">
            <span>Hall: <strong className="text-text-primary">{monitoringInfo?.exam?.hall || 'Hall A-101'}</strong></span>
            <span>&bull;</span>
            <span>Status: <strong className="text-primary">{monitoringInfo?.exam?.status || 'Monitoring'}</strong></span>
            <span>&bull;</span>
            <span>Active Camera: <strong className="text-text-primary">{currentCam?.camera_name || 'North Cam'}</strong></span>
          </div>
        </div>

        {/* Telemetry Chips & Camera Selector */}
        <div className="flex items-center gap-3">
          <div className="px-3 py-1.5 rounded bg-background border border-border text-xs flex items-center gap-3">
            <div>
              <span className="text-[10px] text-text-muted uppercase tracking-wider block">Edge FPS</span>
              <span className="font-mono font-bold text-text-primary">{liveFps} FPS</span>
            </div>
            <div className="h-6 w-[1px] bg-border" />
            <div>
              <span className="text-[10px] text-text-muted uppercase tracking-wider block">Latency</span>
              <span className="font-mono font-bold text-text-primary">{liveLatency}ms</span>
            </div>
            <div className="h-6 w-[1px] bg-border" />
            <div>
              <span className="text-[10px] text-text-muted uppercase tracking-wider block">Stream</span>
              <span className="font-semibold text-status-success">LIVE</span>
            </div>
          </div>

          {/* Camera Select */}
          {cameras.length > 1 && (
            <select
              value={selectedCameraId || ''}
              onChange={(e) => setSelectedCameraId(Number(e.target.value))}
              className="text-xs py-2 px-3 rounded border border-border bg-surface font-medium text-text-primary focus:outline-none"
            >
              {cameras.map((c) => (
                <option key={c.camera_id} value={c.camera_id}>
                  {c.camera_name} ({c.hall})
                </option>
              ))}
            </select>
          )}

          {/* Toggle Overlays */}
          <button
            onClick={() => setShowOverlays(!showOverlays)}
            className={`flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold border transition-colors ${
              showOverlays
                ? 'bg-primary text-white border-primary'
                : 'bg-surface text-text-secondary border-border hover:bg-background'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>Overlays: {showOverlays ? 'ON' : 'OFF'}</span>
          </button>

          {/* Vision Pipeline Inspector Button */}
          <button
            onClick={() => setInspectorModalOpen(true)}
            className="flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold bg-[#22303A] hover:bg-[#2F414E] text-[#9CC0DA] border border-[#3E5260] transition-colors"
            title="Inspect Model Outputs, Keypoints & Telemetry"
          >
            <Eye className="w-3.5 h-3.5 text-[#64B598]" />
            <span>Inspect Vision Pipeline</span>
          </button>

          {/* Change Source / Upload Video Button */}
          <button
            onClick={() => {
              setSourceFeedbackErr(null);
              setSourceFeedbackMsg(null);
              setUploadVideoFile(null);
              setSourceModalOpen(true);
            }}
            className="flex items-center gap-1.5 px-3 py-2 rounded text-xs font-semibold bg-surface hover:bg-background border border-border text-text-primary shadow-sm transition-colors"
            title="Switch between Local Webcam, Demo Video, or Upload Video"
          >
            <Upload className="w-3.5 h-3.5 text-primary" />
            <span>Source / Upload Video</span>
          </button>

          {/* Start/Stop AI Monitoring Button */}
          <button
            onClick={handleToggleMonitoring}
            className={`flex items-center gap-1.5 px-3.5 py-2 rounded text-xs font-semibold shadow-sm transition-colors ${
              monitoringInfo?.exam?.status === 'Monitoring'
                ? 'bg-[#107C41] hover:bg-[#0E6836] text-white'
                : 'bg-[#D83B01] hover:bg-[#B33101] text-white animate-pulse'
            }`}
            title="Start or Pause AI Inference & Real-time Behaviour Monitoring"
          >
            {monitoringInfo?.exam?.status === 'Monitoring' ? (
              <>
                <Square className="w-3.5 h-3.5 fill-current" />
                <span>AI Engine: ACTIVE</span>
              </>
            ) : (
              <>
                <Play className="w-3.5 h-3.5 fill-current" />
                <span>Start AI Monitoring</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Warning banner if monitoring is paused */}
      {monitoringInfo?.exam?.status !== 'Monitoring' && (
        <div className="bg-[#FFF4CE] border border-[#FDE792] text-[#7A5200] p-3 rounded-lg flex items-center justify-between gap-4 text-xs shadow-sm">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-[#D83B01] shrink-0" />
            <div>
              <span className="font-bold">AI Behaviour Analysis Engine is currently IDLE.</span>
              <span className="ml-1 text-[#5E3F00]">Detection models and desk risk scoring are paused until you start the session.</span>
            </div>
          </div>
          <button
            onClick={handleToggleMonitoring}
            className="px-3 py-1.5 bg-[#D83B01] hover:bg-[#B33101] text-white rounded font-semibold text-xs shrink-0 shadow-sm transition-colors"
          >
            Start AI Engine Now
          </button>
        </div>
      )}

      {/* SECTION B & E: Live Video Player and Evidence / Inspector Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Video Area (2 cols) */}
        <div className="lg:col-span-2 bg-[#1B2228] rounded border border-border overflow-hidden shadow-sm flex flex-col">
          <div className="h-9 bg-[#141A1F] border-b border-[#28343D] px-4 flex items-center justify-between text-xs text-sidebar-text">
            <div className="flex items-center gap-2">
              <Video className="w-4 h-4 text-[#8BA4B5]" />
              <span className="font-medium text-white">{currentCam?.camera_name || 'Hall Camera Feed'}</span>
              <span className="text-[11px] text-[#718594]">({currentCam?.resolution || '1280x720'})</span>
            </div>
            <div className="flex items-center gap-3">
              <span className="text-[11px] text-[#718594]">Multi-Threaded Ring Ingestion</span>
              <span className="px-2 py-0.5 rounded text-[10px] bg-[#22303A] text-[#9CC0DA] font-mono">
                RAM BUFFER ONLY
              </span>
            </div>
          </div>

          {/* Video Stream Container */}
          <div className="relative aspect-video bg-black flex items-center justify-center overflow-hidden">
            {selectedCameraId ? (
              <img
                key={`${selectedCameraId}-${showOverlays}`}
                src={`http://localhost:8000/api/cameras/${selectedCameraId}/live-stream?overlays=${showOverlays}&token=${token || ''}`}
                alt="Live Camera Stream"
                className="w-full h-full object-contain"
                onError={(e) => {
                  // Fallback if MJPEG disconnects
                  (e.target as HTMLElement).style.display = 'none';
                }}
              />
            ) : (
              <div className="text-center text-xs text-text-muted">
                Connecting to camera stream...
              </div>
            )}

            {/* In-Video Live Watermark */}
            <div className="absolute top-3 left-3 bg-black/60 backdrop-blur-sm px-2.5 py-1 rounded border border-white/10 text-[10px] font-mono text-white flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-status-critical animate-ping" />
              <span>LIVE ANALYTICS &bull; {currentCam?.camera_name}</span>
            </div>
          </div>
        </div>

        {/* SECTION E: Evidence Inspector / Detailed Desk View (1 col) */}
        <div className="bg-surface rounded border border-border shadow-sm flex flex-col overflow-hidden">
          <div className="p-3.5 border-b border-border bg-background/50 flex items-center justify-between">
            <h3 className="text-xs font-semibold text-text-primary uppercase tracking-wider">
              {selectedAlert ? `Event Evidence: #${selectedAlert.event_id}` : 'Evidence Inspector'}
            </h3>
            {selectedAlert && <StatusBadge status={selectedAlert.reviewed_status} size="sm" />}
          </div>

          <div className="p-4 flex-1 overflow-y-auto space-y-4">
            {selectedAlert ? (
              <>
                {/* Snapshot preview */}
                <div className="relative aspect-video bg-black rounded overflow-hidden border border-border">
                  <img
                    src={`http://localhost:8000/api/evidence/${selectedAlert.event_id}/file?type=snapshot&token=${token || ''}`}
                    alt="Event Snapshot"
                    className="w-full h-full object-cover"
                    onError={(e) => {
                      (e.target as HTMLImageElement).src = 'data:image/svg+xml;utf8,<svg xmlns="http://www.w3.org/2000/svg" width="300" height="200" fill="%23222"><text x="50%" y="50%" fill="%23888" font-size="12" text-anchor="middle">Event Snapshot Saved in RAM Buffer</text></svg>';
                    }}
                  />
                  <div className="absolute bottom-2 left-2 bg-black/70 px-2 py-0.5 rounded text-[10px] text-white font-mono">
                    Desk: {selectedAlert.desk_id} &bull; {new Date(selectedAlert.timestamp).toLocaleTimeString()}
                  </div>
                </div>

                {/* Score bar */}
                <RiskMeter score={selectedAlert.risk_score} />

                {/* Contributing signals explainability */}
                <div className="bg-background rounded p-3 border border-border text-xs">
                  <div className="text-[11px] font-semibold text-text-muted uppercase tracking-wider mb-2">
                    Explainable Visual Signals
                  </div>
                  {selectedAlert.signals && selectedAlert.signals.length > 0 ? (
                    <ul className="space-y-1.5 list-disc list-inside text-text-primary text-xs">
                      {selectedAlert.signals.map((sig, i) => (
                        <li key={i} className="leading-snug">{sig}</li>
                      ))}
                    </ul>
                  ) : (
                    <div className="text-text-muted italic text-[11px]">No specific signals recorded.</div>
                  )}
                </div>

                {/* Actions: Review / Dismiss (Invigilator only enforced!) */}
                {selectedAlert.reviewed_status === 'PENDING_REVIEW' && (
                  <div className="pt-2 border-t border-border">
                    {isInvigilator ? (
                      <div className="grid grid-cols-2 gap-2">
                        <button
                          onClick={() => setReviewModalOpen(true)}
                          className="py-2 px-3 rounded bg-status-success hover:bg-[#376F59] text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors"
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" />
                          <span>Review Alert</span>
                        </button>
                        <button
                          onClick={() => setDismissModalOpen(true)}
                          className="py-2 px-3 rounded bg-status-critical hover:bg-[#9E3E3E] text-white text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors"
                        >
                          <XCircle className="w-3.5 h-3.5" />
                          <span>Dismiss</span>
                        </button>
                      </div>
                    ) : (
                      <div className="p-2.5 rounded bg-background border border-border text-[11px] text-text-secondary text-center">
                        Review actions restricted to assigned Invigilator role.
                      </div>
                    )}
                  </div>
                )}
              </>
            ) : (
              <div className="text-center py-12 text-xs text-text-muted">
                Select an alert from the table below to inspect evidence and signals.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* SECTION C: DESK STATUS GRID */}
      <div className="bg-surface rounded border border-border p-4 shadow-sm">
        <div className="flex items-center justify-between mb-3 pb-2 border-b border-border">
          <div className="flex items-center gap-2">
            <h2 className="text-xs font-bold text-text-primary uppercase tracking-wider">
              Examination Hall Desk Layout Grid ({desks.length} Configured Desks)
            </h2>
          </div>
          <div className="flex items-center gap-3 text-[11px]">
            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-status-success" />
              <span className="text-text-secondary">Normal</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-status-warning" />
              <span className="text-text-secondary">Elevated</span>
            </div>
            <div className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded-sm bg-status-critical" />
              <span className="text-text-secondary">Active Alert</span>
            </div>
          </div>
        </div>

        {desks.length === 0 ? (
          <div className="text-center py-8 text-xs text-text-muted">
            No desks configured for this camera. Configure desk polygons under Desk Configuration.
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3">
            {desks.map((d) => {
              let tileClass = 'border-border bg-background hover:border-primary/50';
              let badgeColor = 'text-status-success bg-status-success-bg';

              if (d.risk_state === 'ALERT') {
                tileClass = 'border-status-critical bg-status-critical-bg text-status-critical animate-pulse';
                badgeColor = 'text-status-critical bg-white border-status-critical';
              } else if (d.risk_state === 'ELEVATED') {
                tileClass = 'border-status-warning bg-status-warning-bg text-status-warning';
                badgeColor = 'text-status-warning bg-white border-status-warning';
              }

              return (
                <div
                  key={d.desk_id}
                  onClick={() => setSelectedDeskId(d.desk_id)}
                  className={`p-3 rounded border cursor-pointer transition-all ${tileClass}`}
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-bold text-text-primary">{d.desk_id}</span>
                    <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded ${badgeColor}`}>
                      {d.risk_state}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-text-secondary">
                    R_d = {d.risk_score?.toFixed(2) || '0.00'}
                  </div>
                  <div className="text-[10px] text-text-muted truncate mt-1">
                    {d.latest_event !== 'None' ? d.latest_event.replace(/_/g, ' ') : 'Normal Posture'}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* SECTION D: LIVE ALERT LIST */}
      <div className="bg-surface rounded border border-border shadow-sm p-4">
        <div className="flex items-center justify-between mb-3 pb-2 border-b border-border">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-status-warning" />
            <h2 className="text-xs font-bold text-text-primary uppercase tracking-wider">
              Real-Time Alert Feed & Invigilator Review Action Queue
            </h2>
          </div>
          <span className="text-xs text-text-muted">
            {alerts.length} alerts pending or processed
          </span>
        </div>

        {alerts.length === 0 ? (
          <div className="text-center py-8 text-xs text-text-muted">
            No suspicious activities recorded. All students within normal baseline.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                  <th className="pb-2">Event ID</th>
                  <th className="pb-2">Time</th>
                  <th className="pb-2">Desk</th>
                  <th className="pb-2">Suspicious Activity</th>
                  <th className="pb-2">Risk Score</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2 text-right">Invigilator Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {alerts.map((al) => (
                  <tr
                    key={al.event_id}
                    onClick={() => setSelectedAlert(al)}
                    className={`cursor-pointer transition-colors ${
                      selectedAlert?.event_id === al.event_id ? 'bg-[#EAEFF1]' : 'hover:bg-background/60'
                    }`}
                  >
                    <td className="py-2.5 font-mono font-medium text-text-primary">#{al.event_id}</td>
                    <td className="py-2.5 font-mono text-text-secondary text-[11px]">
                      {new Date(al.timestamp).toLocaleTimeString()}
                    </td>
                    <td className="py-2.5 font-semibold text-primary">{al.desk_id}</td>
                    <td className="py-2.5 text-text-primary font-medium">
                      {al.event_type.replace(/_/g, ' ')}
                    </td>
                    <td className="py-2.5 font-mono font-bold text-status-critical">
                      R_d = {al.risk_score}
                    </td>
                    <td className="py-2.5">
                      <StatusBadge status={al.reviewed_status} size="sm" />
                    </td>
                    <td className="py-2.5 text-right">
                      {al.reviewed_status === 'PENDING_REVIEW' ? (
                        isInvigilator ? (
                          <div className="inline-flex gap-2">
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedAlert(al);
                                setReviewModalOpen(true);
                              }}
                              className="px-2.5 py-1 rounded bg-status-success hover:bg-[#376F59] text-white text-[11px] font-semibold transition-colors"
                            >
                              Review
                            </button>
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedAlert(al);
                                setDismissModalOpen(true);
                              }}
                              className="px-2.5 py-1 rounded bg-status-critical hover:bg-[#9E3E3E] text-white text-[11px] font-semibold transition-colors"
                            >
                              Dismiss
                            </button>
                          </div>
                        ) : (
                          <span className="text-[11px] text-text-muted italic">Invigilator Review Required</span>
                        )
                      ) : (
                        <span className="text-[11px] text-text-secondary font-medium">
                          {al.reviewed_status === 'REVIEWED' ? 'Reviewed' : 'Dismissed'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Review Dialog Modal */}
      {reviewModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px]">
          <div className="bg-surface rounded border border-border w-full max-w-md p-6 shadow-xl">
            <h3 className="text-sm font-bold text-text-primary mb-1">
              Confirm Alert Review &bull; Event #{selectedAlert?.event_id}
            </h3>
            <p className="text-xs text-text-secondary mb-4">
              Desk: <span className="font-semibold text-text-primary">{selectedAlert?.desk_id}</span> &bull; Activity: {selectedAlert?.event_type.replace(/_/g, ' ')}
            </p>

            {actionError && (
              <div className="mb-3 p-2 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30">
                {actionError}
              </div>
            )}

            <label className="block text-xs font-semibold text-text-primary mb-1">
              Invigilator Observations (Optional)
            </label>
            <textarea
              value={reviewNotes}
              onChange={(e) => setReviewNotes(e.target.value)}
              placeholder="e.g. Observed student consulting pocket notes. Warned invigilator on duty."
              className="w-full text-xs p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none mb-4"
              rows={3}
            />

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setReviewModalOpen(false)}
                className="px-3 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
              >
                Cancel
              </button>
              <button
                onClick={handleReviewSubmit}
                className="px-4 py-1.5 rounded text-xs font-semibold text-white bg-status-success hover:bg-[#376F59]"
              >
                Submit Review
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Dismiss Dialog Modal */}
      {dismissModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px]">
          <div className="bg-surface rounded border border-border w-full max-w-md p-6 shadow-xl">
            <h3 className="text-sm font-bold text-text-primary mb-1">
              Dismiss Alert &bull; Event #{selectedAlert?.event_id}
            </h3>
            <p className="text-xs text-text-secondary mb-4">
              Enter the institutional reason for dismissing this alert. This decision is preserved in the audit log.
            </p>

            {actionError && (
              <div className="mb-3 p-2 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30">
                {actionError}
              </div>
            )}

            <label className="block text-xs font-semibold text-text-primary mb-1">
              Dismissal Justification (Required)
            </label>
            <input
              type="text"
              required
              value={dismissReason}
              onChange={(e) => setDismissReason(e.target.value)}
              placeholder="e.g. Student dropped pencil and picked it up. False positive."
              className="w-full text-xs p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none mb-4"
            />

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setDismissModalOpen(false)}
                className="px-3 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
              >
                Cancel
              </button>
              <button
                onClick={handleDismissSubmit}
                className="px-4 py-1.5 rounded text-xs font-semibold text-white bg-status-critical hover:bg-[#9E3E3E]"
              >
                Confirm Dismissal
              </button>
            </div>
          </div>
        </div>
      )}
      {/* Diagnostic Vision Inspector Modal */}
      <VisionInspectorModal
        isOpen={inspectorModalOpen}
        onClose={() => setInspectorModalOpen(false)}
        cameraId={selectedCameraId}
      />

      {/* Source Quick Switch & Video Upload Modal */}
      {sourceModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[1px]">
          <div className="bg-surface rounded-lg border border-border w-full max-w-lg p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-text-primary">
                  Camera Stream Source & Video Ingestion
                </h3>
                <p className="text-xs text-text-secondary mt-0.5">
                  Select a live physical webcam or upload a pre-recorded examination video for immediate monitoring.
                </p>
              </div>
              <button
                onClick={() => setSourceModalOpen(false)}
                className="text-text-muted hover:text-text-primary text-base font-bold"
              >
                &times;
              </button>
            </div>

            {sourceFeedbackErr && (
              <div className="p-3 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30 flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 shrink-0" />
                <span>{sourceFeedbackErr}</span>
              </div>
            )}

            {sourceFeedbackMsg && (
              <div className="p-3 bg-status-success-bg text-status-success text-xs rounded border border-status-success/30 flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{sourceFeedbackMsg}</span>
              </div>
            )}

            {/* Quick Switch Preset Buttons */}
            <div className="bg-background/60 p-3.5 rounded border border-border space-y-2">
              <span className="text-[11px] font-semibold text-text-primary block">
                Quick Switch Current Camera Feed (#{selectedCameraId || 1}):
              </span>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  disabled={switchingSource}
                  onClick={() => handleSwitchCurrentFeed('webcam')}
                  className="p-2.5 rounded border border-border bg-surface hover:bg-background text-xs font-semibold text-text-primary flex items-center justify-center gap-2 transition-colors shadow-sm disabled:opacity-50"
                >
                  <Monitor className="w-4 h-4 text-primary" />
                  <span>Local Webcam (0)</span>
                </button>

                <button
                  type="button"
                  disabled={switchingSource}
                  onClick={() => handleSwitchCurrentFeed('demo')}
                  className="p-2.5 rounded border border-border bg-surface hover:bg-background text-xs font-semibold text-text-primary flex items-center justify-center gap-2 transition-colors shadow-sm disabled:opacity-50"
                >
                  <Film className="w-4 h-4 text-accent" />
                  <span>Demo Exam Video</span>
                </button>
              </div>
            </div>

            {/* Upload Video Section */}
            <form onSubmit={handleUploadExamVideoLive} className="space-y-3 pt-1 border-t border-border text-xs">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Upload Examination Recording (.mp4, .avi, .mov)
                </label>
                <div
                  onClick={() => liveFileInputRef.current?.click()}
                  className="border-2 border-dashed border-border hover:border-primary rounded-lg p-5 text-center cursor-pointer bg-background/40 transition-colors"
                >
                  <input
                    ref={liveFileInputRef}
                    type="file"
                    accept=".mp4,.avi,.mov,.mkv,.webm"
                    className="hidden"
                    onChange={handleLiveFileSelect}
                  />
                  {uploadVideoFile ? (
                    <div className="space-y-1">
                      <Film className="w-6 h-6 text-primary mx-auto" />
                      <div className="font-semibold text-text-primary">{uploadVideoFile.name}</div>
                      <div className="text-[10px] text-text-muted">
                        {(uploadVideoFile.size / (1024 * 1024)).toFixed(2)} MB &bull; Ready to ingest
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-1">
                      <Upload className="w-6 h-6 text-text-muted mx-auto" />
                      <div className="font-semibold text-text-primary">Click to select exam video or drop file here</div>
                      <div className="text-[10px] text-text-muted">Directly processes through YOLOv8 & Behaviour Engine</div>
                    </div>
                  )}
                </div>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Camera Feed Title
                </label>
                <input
                  type="text"
                  value={uploadVideoName}
                  onChange={(e) => setUploadVideoName(e.target.value)}
                  placeholder="e.g. Session 1 Footage - North Camera"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              {uploadingExamVideo && (
                <div className="space-y-1">
                  <div className="flex justify-between text-[11px] text-text-secondary">
                    <span>Uploading and initializing desk tracking...</span>
                    <span>{uploadVideoProgress}%</span>
                  </div>
                  <div className="w-full h-2 bg-background rounded-full overflow-hidden border border-border">
                    <div
                      className="h-full bg-primary transition-all duration-300"
                      style={{ width: `${uploadVideoProgress}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  disabled={uploadingExamVideo || switchingSource}
                  onClick={() => setSourceModalOpen(false)}
                  className="px-3.5 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={uploadingExamVideo || !uploadVideoFile}
                  className="px-4 py-1.5 rounded text-xs font-semibold text-white bg-primary hover:bg-primary-hover disabled:opacity-50 flex items-center gap-1.5 shadow-sm"
                >
                  {uploadingExamVideo ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Uploading...</span>
                    </>
                  ) : (
                    <>
                      <Upload className="w-3.5 h-3.5" />
                      <span>Ingest & Monitor Video</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
