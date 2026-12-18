import React, { useState } from 'react';
import {
  Activity,
  Upload,
  Camera,
  Play,
  Cpu,
  CheckCircle2,
  AlertTriangle,
  X,
  Eye,
  RefreshCw
} from 'lucide-react';
import api from '../../services/api';

interface VisionInspectorModalProps {
  isOpen: boolean;
  onClose: () => void;
  cameraId?: number | null;
}

export const VisionInspectorModal: React.FC<VisionInspectorModalProps> = ({
  isOpen,
  onClose,
  cameraId
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [result, setResult] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleRunInspection = async (useUpload: boolean = false) => {
    setLoading(true);
    setError(null);
    setResult(null);

    try {
      const formData = new FormData();
      if (useUpload && selectedFile) {
        formData.append('file', selectedFile);
      } else if (cameraId) {
        formData.append('camera_id', cameraId.toString());
      }

      const res = await api.post('/vision/inspect-frame', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      setResult(res.data);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Inference inspection failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-[1px] p-4 overflow-y-auto">
      <div className="bg-surface rounded border border-border w-full max-w-5xl p-6 shadow-2xl my-8">
        {/* Header */}
        <div className="flex items-center justify-between pb-3 border-b border-border mb-4">
          <div className="flex items-center gap-2">
            <Activity className="w-5 h-5 text-primary" />
            <div>
              <h2 className="text-base font-bold text-text-primary">
                Edge Computer Vision & Pose Diagnostics Inspector
              </h2>
              <span className="text-xs text-text-secondary">
                Verify real YOLOv8-Nano object detection, 2D pose estimation, head yaw/pitch, and desk association in volatile RAM.
              </span>
            </div>
          </div>
          <button onClick={onClose} className="text-text-muted hover:text-text-primary">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Action Controls Bar */}
        <div className="bg-background rounded border border-border p-3.5 mb-4 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-3">
            <button
              onClick={() => handleRunInspection(false)}
              disabled={loading}
              className="flex items-center gap-1.5 px-3 py-2 rounded bg-primary hover:bg-primary-hover disabled:opacity-50 text-white font-semibold transition-colors"
            >
              <Camera className="w-4 h-4" />
              <span>Inspect Live Camera Frame</span>
            </button>

            <span className="text-text-muted font-medium">or</span>

            <label className="flex items-center gap-1.5 px-3 py-2 rounded border border-border bg-surface hover:bg-[#EAEFF1] cursor-pointer text-text-primary font-medium transition-colors">
              <Upload className="w-4 h-4 text-text-secondary" />
              <span>{selectedFile ? selectedFile.name : 'Upload Test Image'}</span>
              <input
                type="file"
                accept="image/*"
                className="hidden"
                onChange={(e) => {
                  if (e.target.files && e.target.files[0]) {
                    setSelectedFile(e.target.files[0]);
                  }
                }}
              />
            </label>

            {selectedFile && (
              <button
                onClick={() => handleRunInspection(true)}
                disabled={loading}
                className="px-3 py-2 rounded bg-status-success hover:bg-[#376F59] text-white font-semibold transition-colors"
              >
                Run on Uploaded Image
              </button>
            )}
          </div>

          <div className="text-[11px] text-text-secondary font-mono">
            Privacy: Frame processed strictly in RAM buffer
          </div>
        </div>

        {error && (
          <div className="p-3 mb-4 rounded bg-status-critical-bg text-status-critical border border-status-critical/30 text-xs flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loading && (
          <div className="py-20 flex flex-col items-center justify-center gap-3">
            <RefreshCw className="w-8 h-8 text-primary animate-spin" />
            <span className="text-xs font-semibold text-text-primary">
              Running CPU edge inference (YOLOv8-Nano + Pose)...
            </span>
          </div>
        )}

        {/* Results Workspace */}
        {result && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            {/* Annotated Output Frame (2 cols) */}
            <div className="lg:col-span-2 bg-black rounded border border-border overflow-hidden flex flex-col">
              <div className="p-2.5 bg-[#141A1F] border-b border-[#28343D] flex items-center justify-between text-xs text-sidebar-text">
                <span className="font-semibold text-white">Visual Inference Output (Overlays Generated in RAM)</span>
                <span className="font-mono text-[11px] text-[#9CC0DA]">{result.frame_dimensions}</span>
              </div>
              <div className="relative aspect-video flex items-center justify-center bg-black">
                <img
                  src={result.annotated_image_base64}
                  alt="Annotated Model Output"
                  className="w-full h-full object-contain"
                />
              </div>
            </div>

            {/* Diagnostic Metrics & Telemetry (1 col) */}
            <div className="bg-surface rounded border border-border p-4 flex flex-col overflow-y-auto max-h-[500px] text-xs space-y-4">
              <div>
                <h3 className="font-bold text-text-primary uppercase tracking-wider text-[11px] pb-1 border-b border-border mb-2">
                  Inference Performance Telemetry
                </h3>
                <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
                  <div className="p-2 bg-background rounded border border-border">
                    <span className="text-text-muted block text-[10px]">Object Det Latency</span>
                    <strong className="text-primary">{result.inference_telemetry.detection_latency_ms} ms</strong>
                  </div>
                  <div className="p-2 bg-background rounded border border-border">
                    <span className="text-text-muted block text-[10px]">Pose Latency</span>
                    <strong className="text-primary">{result.inference_telemetry.pose_latency_ms} ms</strong>
                  </div>
                  <div className="p-2 bg-background rounded border border-border">
                    <span className="text-text-muted block text-[10px]">Motion Score</span>
                    <strong className="text-text-primary">{result.motion_score}</strong>
                  </div>
                  <div className="p-2 bg-background rounded border border-border">
                    <span className="text-text-muted block text-[10px]">Total Latency</span>
                    <strong className="text-status-success">{result.inference_telemetry.total_latency_ms} ms</strong>
                  </div>
                </div>
              </div>

              {/* Detected Objects */}
              <div>
                <h3 className="font-bold text-text-primary uppercase tracking-wider text-[11px] pb-1 border-b border-border mb-2">
                  Detected Objects ({result.detections.length})
                </h3>
                {result.detections.length === 0 ? (
                  <span className="text-[11px] text-text-muted italic">No objects above threshold</span>
                ) : (
                  <div className="space-y-1.5">
                    {result.detections.map((d: any, idx: number) => (
                      <div key={idx} className="p-2 bg-background rounded border border-border text-[11px] flex justify-between items-center">
                        <div>
                          <span className="font-semibold text-text-primary capitalize">{d.class_name}</span>
                          <span className="text-text-muted ml-2 font-mono">{(d.confidence * 100).toFixed(0)}% conf</span>
                        </div>
                        <span className="font-mono text-primary font-bold">
                          {d.desk_id || 'Unassigned'}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Pose & Behaviour Extracted Features */}
              <div>
                <h3 className="font-bold text-text-primary uppercase tracking-wider text-[11px] pb-1 border-b border-border mb-2">
                  Pose & Movement Features ({result.pose_features.length})
                </h3>
                {result.pose_features.length === 0 ? (
                  <span className="text-[11px] text-text-muted italic">No pose instances detected</span>
                ) : (
                  <div className="space-y-2">
                    {result.pose_features.map((p: any, idx: number) => (
                      <div key={idx} className="p-2.5 bg-background rounded border border-border text-[11px] space-y-1">
                        <div className="flex justify-between font-bold text-primary">
                          <span>Student #{idx + 1}</span>
                          <span>{p.desk_id || 'Unassigned Desk'}</span>
                        </div>
                        {p.head_features?.valid ? (
                          <div className="text-text-secondary">
                            Head Yaw: <strong className="text-text-primary font-mono">{p.head_features.yaw_deg}°</strong> ({p.head_features.direction}) &bull; Pitch: <strong className="text-text-primary font-mono">{p.head_features.pitch_deg}°</strong>
                          </div>
                        ) : (
                          <div className="text-text-muted italic text-[10px]">Head keypoint confidence insufficient</div>
                        )}
                        <div className="text-[10px] text-text-secondary">
                          Hands Below Desk: <strong className={p.hand_features?.hands_under_desk ? 'text-status-critical font-bold' : 'text-status-success'}>
                            {p.hand_features?.hands_under_desk ? 'YES (Trigger)' : 'NO'}
                          </strong>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
