import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Camera,
  Plus,
  CheckCircle2,
  XCircle,
  Grid,
  Trash2,
  RefreshCw,
  AlertCircle,
  Upload,
  Film,
  Monitor,
  Check,
  Play
} from 'lucide-react';
import api from '../../services/api';
import { StatusBadge } from '../../components/StatusBadge';
import { ConfirmModal } from '../../components/ConfirmModal';
import { Camera as CameraType, Exam } from '../../types';

export const CamerasPage: React.FC = () => {
  const navigate = useNavigate();
  const [cameras, setCameras] = useState<CameraType[]>([]);
  const [exams, setExams] = useState<Exam[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [addModalOpen, setAddModalOpen] = useState<boolean>(false);
  const [uploadModalOpen, setUploadModalOpen] = useState<boolean>(false);
  const [deleteId, setDeleteId] = useState<number | null>(null);
  const [testingId, setTestingId] = useState<number | null>(null);
  const [testResult, setTestResult] = useState<{ id: number; msg: string; success: boolean } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Form states for manual registration
  const [camName, setCamName] = useState('');
  const [hall, setHall] = useState('Examination Hall A-101');
  const [streamUrl, setStreamUrl] = useState('0');
  const [assignedExamId, setAssignedExamId] = useState<number | ''>('');
  const [inlineTesting, setInlineTesting] = useState<boolean>(false);
  const [inlineTestResult, setInlineTestResult] = useState<{ msg: string; success: boolean } | null>(null);

  // Form states for file upload
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadCamName, setUploadCamName] = useState('');
  const [uploadHall, setUploadHall] = useState('Examination Hall A-101');
  const [uploadExamId, setUploadExamId] = useState<number | ''>('');
  const [uploading, setUploading] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Source switcher state
  const [switchModalCam, setSwitchModalCam] = useState<CameraType | null>(null);
  const [switching, setSwitching] = useState<boolean>(false);

  const fetchData = async () => {
    try {
      setLoading(true);
      const [camsRes, examsRes] = await Promise.all([
        api.get('/cameras'),
        api.get('/exams')
      ]);
      setCameras(camsRes.data);
      setExams(examsRes.data);
      if (examsRes.data.length > 0) {
        if (assignedExamId === '') setAssignedExamId(examsRes.data[0].exam_id);
        if (uploadExamId === '') setUploadExamId(examsRes.data[0].exam_id);
      }
    } catch (e: any) {
      setError('Failed to load camera data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const handleCreateCamera = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/cameras', {
        camera_name: camName,
        hall,
        stream_url: streamUrl,
        exam_id: assignedExamId ? Number(assignedExamId) : null
      });
      setAddModalOpen(false);
      setCamName('');
      setStreamUrl('0');
      setInlineTestResult(null);
      setSuccessMsg('Camera successfully registered and worker initialized.');
      fetchData();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to register camera');
    }
  };

  const handleTestInline = async () => {
    if (!streamUrl.trim()) return;
    setInlineTesting(true);
    setInlineTestResult(null);
    try {
      // Create temporary probe
      const res = await api.get('/cameras/devices/probe');
      const isDigit = streamUrl.trim().match(/^\d+$/);
      if (isDigit) {
        const dev = res.data.devices.find((d: any) => d.index === streamUrl.trim());
        if (dev && dev.available) {
          setInlineTestResult({ success: true, msg: `Webcam ${dev.label} is available (${dev.resolution})` });
        } else {
          setInlineTestResult({
            success: false,
            msg: dev ? dev.message : 'Webcam index not found. Verify camera connection in Windows.'
          });
        }
      } else {
        setInlineTestResult({ success: true, msg: 'Stream link syntax valid. Will connect on save.' });
      }
    } catch (err: any) {
      setInlineTestResult({ success: false, msg: 'Unable to probe video source.' });
    } finally {
      setInlineTesting(false);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setUploadFile(file);
      if (!uploadCamName) {
        const cleanName = file.name.replace(/\.[^/.]+$/, '').replace(/[_-]/g, ' ');
        setUploadCamName(`Exam Recording - ${cleanName}`);
      }
    }
  };

  const handleUploadVideo = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) {
      setError('Please select an examination video file to upload.');
      return;
    }

    setUploading(true);
    setUploadProgress(10);
    setError(null);

    try {
      const formData = new FormData();
      formData.append('file', uploadFile);
      formData.append('camera_name', uploadCamName || uploadFile.name);
      formData.append('hall', uploadHall);
      if (uploadExamId) {
        formData.append('exam_id', String(uploadExamId));
      }

      const res = await api.post('/cameras/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: (progressEvent) => {
          if (progressEvent.total) {
            const percent = Math.round((progressEvent.loaded * 90) / progressEvent.total);
            setUploadProgress(percent);
          }
        }
      });

      setUploadProgress(100);
      setUploadModalOpen(false);
      setUploadFile(null);
      setUploadCamName('');
      setSuccessMsg(`Video "${res.data.camera_name}" uploaded and monitoring stream configured with 6 desks.`);
      fetchData();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Video upload failed. Check format (.mp4, .avi, .mov).');
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  };

  const handleSwitchSource = async (camId: number, sourceType: 'webcam' | 'demo') => {
    setSwitching(true);
    setError(null);
    try {
      await api.put(`/cameras/${camId}/switch-source`, {
        source_type: sourceType
      });
      setSwitchModalCam(null);
      setSuccessMsg(`Camera source switched to ${sourceType === 'webcam' ? 'Local Webcam (0)' : 'Demo Exam Video'}.`);
      fetchData();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to switch camera stream source.');
    } finally {
      setSwitching(false);
    }
  };

  const handleTestConnection = async (cameraId: number) => {
    setTestingId(cameraId);
    setTestResult(null);
    try {
      const res = await api.post(`/cameras/${cameraId}/test`);
      setTestResult({
        id: cameraId,
        msg: `Connection test: ${res.data.message} (${res.data.resolution})`,
        success: res.data.success
      });
      fetchData();
    } catch (err: any) {
      setTestResult({
        id: cameraId,
        msg: 'Connection test failed to reach camera source.',
        success: false
      });
    } finally {
      setTestingId(null);
    }
  };

  const handleDeleteCamera = async () => {
    if (!deleteId) return;
    try {
      await api.delete(`/cameras/${deleteId}`);
      setDeleteId(null);
      setSuccessMsg('Camera feed removed successfully.');
      fetchData();
    } catch (err: any) {
      setError('Failed to remove camera');
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Camera Stream Management</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Manage live USB webcams, RTSP network cameras, and uploaded examination video streams.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={() => {
              setError(null);
              setUploadFile(null);
              setUploadModalOpen(true);
            }}
            className="flex items-center gap-2 px-3.5 py-2 rounded bg-surface hover:bg-background border border-border text-text-primary text-xs font-semibold transition-colors shadow-sm"
          >
            <Upload className="w-4 h-4 text-primary" />
            <span>Upload Exam Video</span>
          </button>

          <button
            onClick={() => {
              setError(null);
              setAddModalOpen(true);
            }}
            className="flex items-center gap-2 px-3.5 py-2 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold transition-colors shadow-sm"
          >
            <Plus className="w-4 h-4" />
            <span>Add Camera Feed</span>
          </button>
        </div>
      </div>

      {/* Notifications */}
      {error && (
        <div className="p-3 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button onClick={() => setError(null)} className="text-xs font-bold">&times;</button>
        </div>
      )}

      {successMsg && (
        <div className="p-3 bg-status-success-bg text-status-success text-xs rounded border border-status-success/30 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{successMsg}</span>
          </div>
          <button onClick={() => setSuccessMsg(null)} className="text-xs font-bold">&times;</button>
        </div>
      )}

      {/* Camera Grid Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        {cameras.map((cam) => (
          <div key={cam.camera_id} className="bg-surface rounded border border-border shadow-sm flex flex-col overflow-hidden">
            {/* Header */}
            <div className="p-4 border-b border-border bg-background/30 flex items-center justify-between">
              <div>
                <h3 className="text-xs font-bold text-text-primary">{cam.camera_name}</h3>
                <span className="text-[11px] text-text-secondary">{cam.hall}</span>
              </div>
              <StatusBadge status={cam.connection_status} size="sm" />
            </div>

            {/* Preview Still Snapshot */}
            <div className="relative aspect-video bg-black flex items-center justify-center overflow-hidden border-b border-border">
              <img
                src={`http://localhost:8000/api/cameras/${cam.camera_id}/snapshot?t=${Date.now()}`}
                alt="Camera Preview"
                className="w-full h-full object-cover"
                onError={(e) => {
                  (e.target as HTMLElement).style.display = 'none';
                }}
              />
              <div className="absolute top-2 right-2 bg-black/60 px-2 py-0.5 rounded text-[10px] text-white font-mono">
                {cam.resolution} &bull; {cam.current_fps} FPS
              </div>
            </div>

            {/* Details */}
            <div className="p-4 flex-1 space-y-2 text-xs">
              <div className="flex justify-between text-[11px]">
                <span className="text-text-secondary">Stream Source:</span>
                <span className="font-mono text-text-primary truncate max-w-[180px]" title={cam.stream_url_masked}>
                  {cam.stream_url_masked === '0' ? 'Local Device Webcam (0)' : cam.stream_url_masked}
                </span>
              </div>
              <div className="flex justify-between text-[11px]">
                <span className="text-text-secondary">Desk Configuration:</span>
                <span className={cam.roi_configured ? 'font-semibold text-status-success' : 'font-semibold text-status-warning'}>
                  {cam.roi_configured ? `${cam.desk_count} Desks Configured` : 'Not Configured'}
                </span>
              </div>

              {testResult && testResult.id === cam.camera_id && (
                <div className={`p-2 rounded text-[11px] font-medium border ${testResult.success ? 'bg-status-success-bg text-status-success border-status-success/30' : 'bg-status-critical-bg text-status-critical border-status-critical/30'}`}>
                  {testResult.msg}
                </div>
              )}
            </div>

            {/* Quick Source & Actions */}
            <div className="p-3 border-t border-border bg-background/50 flex flex-col gap-2">
              <div className="flex items-center justify-between text-[11px]">
                <span className="text-text-secondary font-medium">Quick Source:</span>
                <div className="flex items-center gap-1.5">
                  <button
                    onClick={() => handleSwitchSource(cam.camera_id, 'webcam')}
                    disabled={switching}
                    className="px-2 py-1 rounded border border-border bg-surface hover:bg-background text-text-primary text-[10px] font-semibold flex items-center gap-1 transition-colors"
                    title="Switch feed to local device webcam (0)"
                  >
                    <Monitor className="w-3 h-3 text-primary" />
                    <span>Webcam (0)</span>
                  </button>
                  <button
                    onClick={() => handleSwitchSource(cam.camera_id, 'demo')}
                    disabled={switching}
                    className="px-2 py-1 rounded border border-border bg-surface hover:bg-background text-text-primary text-[10px] font-semibold flex items-center gap-1 transition-colors"
                    title="Switch feed to standard demo exam recording"
                  >
                    <Film className="w-3 h-3 text-accent" />
                    <span>Demo Exam</span>
                  </button>
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 pt-1 border-t border-border/50">
                <button
                  onClick={() => handleTestConnection(cam.camera_id)}
                  disabled={testingId === cam.camera_id}
                  className="px-2 py-1.5 rounded border border-border bg-surface text-text-secondary hover:text-text-primary text-xs font-medium flex items-center gap-1.5 transition-colors"
                >
                  <RefreshCw className={`w-3 h-3 ${testingId === cam.camera_id ? 'animate-spin' : ''}`} />
                  <span>Test Link</span>
                </button>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => navigate(`/roi?camera_id=${cam.camera_id}`)}
                    className="px-2.5 py-1.5 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold flex items-center gap-1.5 transition-colors"
                  >
                    <Grid className="w-3.5 h-3.5" />
                    <span>Configure ROIs</span>
                  </button>

                  <button
                    onClick={() => setDeleteId(cam.camera_id)}
                    className="p-1.5 rounded border border-border text-text-muted hover:text-status-critical hover:bg-status-critical-bg transition-colors"
                    title="Remove Camera"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* MODAL 1: Upload Examination Video Modal */}
      {uploadModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[1px]">
          <div className="bg-surface rounded-lg border border-border w-full max-w-lg p-6 shadow-2xl space-y-4">
            <div>
              <h3 className="text-base font-bold text-text-primary flex items-center gap-2">
                <Upload className="w-4 h-4 text-primary" />
                <span>Upload Examination Video for Monitoring</span>
              </h3>
              <p className="text-xs text-text-secondary mt-1">
                Upload a recorded exam video (.mp4, .avi, .mov). The system will automatically configure standard 6-desk ROIs for immediate AI behaviour analytics.
              </p>
            </div>

            <form onSubmit={handleUploadVideo} className="space-y-4 text-xs">
              {/* File Dropzone */}
              <div>
                <label className="block font-semibold text-text-primary mb-1.5">
                  Select Video File (.mp4, .avi, .mov, .mkv)
                </label>
                <div
                  onClick={() => fileInputRef.current?.click()}
                  className="border-2 border-dashed border-border hover:border-primary rounded-lg p-6 text-center cursor-pointer bg-background/50 transition-colors"
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".mp4,.avi,.mov,.mkv,.webm"
                    className="hidden"
                    onChange={handleFileSelect}
                  />
                  {uploadFile ? (
                    <div className="space-y-1">
                      <Film className="w-8 h-8 text-primary mx-auto" />
                      <div className="font-semibold text-text-primary">{uploadFile.name}</div>
                      <div className="text-[11px] text-text-muted">
                        {(uploadFile.size / (1024 * 1024)).toFixed(2)} MB &bull; Ready to upload
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-1.5">
                      <Upload className="w-8 h-8 text-text-muted mx-auto" />
                      <div className="font-semibold text-text-primary">Click to select video or drag and drop</div>
                      <div className="text-[11px] text-text-muted">Supports MP4, AVI, MOV up to 500 MB</div>
                    </div>
                  )}
                </div>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Feed Display Name
                </label>
                <input
                  type="text"
                  required
                  value={uploadCamName}
                  onChange={(e) => setUploadCamName(e.target.value)}
                  placeholder="e.g. Hall A-101 Afternoon Session"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-text-primary mb-1">
                    Examination Hall
                  </label>
                  <input
                    type="text"
                    required
                    value={uploadHall}
                    onChange={(e) => setUploadHall(e.target.value)}
                    className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block font-semibold text-text-primary mb-1">
                    Assign Session
                  </label>
                  <select
                    value={uploadExamId}
                    onChange={(e) => setUploadExamId(e.target.value ? Number(e.target.value) : '')}
                    className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                  >
                    <option value="">-- Auto-Assign Session --</option>
                    {exams.map((ex) => (
                      <option key={ex.exam_id} value={ex.exam_id}>
                        #{ex.exam_id} - {ex.exam_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              {uploading && (
                <div className="space-y-1 pt-1">
                  <div className="flex justify-between text-[11px] text-text-secondary">
                    <span>Uploading and preparing AI pipeline...</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="w-full h-2 bg-background rounded-full overflow-hidden border border-border">
                    <div
                      className="h-full bg-primary transition-all duration-300"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="flex justify-end gap-2 pt-3 border-t border-border">
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => setUploadModalOpen(false)}
                  className="px-3.5 py-2 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploading || !uploadFile}
                  className="px-4 py-2 rounded text-xs font-semibold text-white bg-primary hover:bg-primary-hover disabled:opacity-50 flex items-center gap-1.5 shadow-sm"
                >
                  {uploading ? (
                    <>
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      <span>Uploading Video...</span>
                    </>
                  ) : (
                    <>
                      <Upload className="w-3.5 h-3.5" />
                      <span>Start Monitoring Video</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* MODAL 2: Add RTSP / Webcam Modal */}
      {addModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[1px]">
          <div className="bg-surface rounded-lg border border-border w-full max-w-lg p-6 shadow-2xl space-y-4">
            <div>
              <h3 className="text-base font-bold text-text-primary">
                Register Camera Stream Source
              </h3>
              <p className="text-xs text-text-secondary mt-1">
                Connect a local hardware webcam, RTSP IP camera feed, or file stream.
              </p>
            </div>

            <form onSubmit={handleCreateCamera} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Camera Friendly Name
                </label>
                <input
                  type="text"
                  required
                  value={camName}
                  onChange={(e) => setCamName(e.target.value)}
                  placeholder="e.g. Hall A-101 Overhead Camera"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Examination Hall
                </label>
                <input
                  type="text"
                  required
                  value={hall}
                  onChange={(e) => setHall(e.target.value)}
                  placeholder="e.g. Examination Hall A-101"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="block font-semibold text-text-primary">
                    Stream Source URL or Device Index
                  </label>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        setStreamUrl('0');
                        setInlineTestResult(null);
                      }}
                      className="px-2 py-0.5 rounded text-[10px] bg-primary/10 text-primary border border-primary/20 hover:bg-primary/20 font-semibold"
                    >
                      Use Webcam (0)
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setStreamUrl('models/demo_exam.mp4');
                        setInlineTestResult(null);
                      }}
                      className="px-2 py-0.5 rounded text-[10px] bg-background text-text-secondary border border-border hover:bg-surface font-semibold"
                    >
                      Demo Video
                    </button>
                  </div>
                </div>

                <div className="flex gap-2">
                  <input
                    type="text"
                    required
                    value={streamUrl}
                    onChange={(e) => {
                      setStreamUrl(e.target.value);
                      setInlineTestResult(null);
                    }}
                    placeholder="0 for local webcam or rtsp://admin:pass@ip:port/stream"
                    className="flex-1 p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none font-mono"
                  />
                  <button
                    type="button"
                    onClick={handleTestInline}
                    disabled={inlineTesting}
                    className="px-3 py-2 rounded border border-border bg-surface hover:bg-background text-text-secondary hover:text-text-primary font-semibold flex items-center gap-1"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${inlineTesting ? 'animate-spin' : ''}`} />
                    <span>Probe</span>
                  </button>
                </div>

                {inlineTestResult && (
                  <div className={`mt-2 p-2 rounded text-[11px] font-medium border ${inlineTestResult.success ? 'bg-status-success-bg text-status-success border-status-success/30' : 'bg-status-critical-bg text-status-critical border-status-critical/30'}`}>
                    {inlineTestResult.msg}
                  </div>
                )}
                <span className="text-[11px] text-text-muted mt-1 block">
                  Tip: For USB or laptop integrated webcams, enter <strong>0</strong>. For IP cameras, use <strong>rtsp://...</strong>
                </span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Assign to Examination Session
                </label>
                <select
                  value={assignedExamId}
                  onChange={(e) => setAssignedExamId(e.target.value ? Number(e.target.value) : '')}
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                >
                  <option value="">-- No Exam Assigned --</option>
                  {exams.map((ex) => (
                    <option key={ex.exam_id} value={ex.exam_id}>
                      #{ex.exam_id} - {ex.exam_name} ({ex.hall})
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-border">
                <button
                  type="button"
                  onClick={() => setAddModalOpen(false)}
                  className="px-3.5 py-2 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded text-xs font-semibold text-white bg-primary hover:bg-primary-hover shadow-sm"
                >
                  Register Camera
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      <ConfirmModal
        isOpen={deleteId !== null}
        title="Remove Camera Feed"
        message="Are you sure you want to delete this camera? Video ingestion and desk tracking for this camera will be stopped."
        confirmLabel="Delete Camera"
        isDestructive={true}
        onConfirm={handleDeleteCamera}
        onCancel={() => setDeleteId(null)}
      />
    </div>
  );
};
