import React, { useState, useEffect } from 'react';
import { Settings, Sliders, Shield, Save, CheckCircle2, AlertCircle, RefreshCw, Cpu } from 'lucide-react';
import api from '../../services/api';

export const SettingsPage: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'general' | 'processing' | 'behaviour' | 'risk' | 'evidence'>('behaviour');
  const [loading, setLoading] = useState<boolean>(true);
  const [saving, setSaving] = useState<boolean>(false);
  const [statusMsg, setStatusMsg] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  // Settings State
  const [general, setGeneral] = useState<any>({});
  const [processing, setProcessing] = useState<any>({});
  const [behaviour, setBehaviour] = useState<any>({});
  const [risk, setRisk] = useState<any>({});
  const [evidence, setEvidence] = useState<any>({});

  const fetchSettings = async () => {
    try {
      setLoading(true);
      const res = await api.get('/system/settings');
      setGeneral(res.data.general || {});
      setProcessing(res.data.processing || {});
      setBehaviour(res.data.behaviour || {});
      setRisk(res.data.risk_weights || {});
      setEvidence(res.data.evidence || {});
    } catch (e) {
      console.error('Failed to load settings', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSettings();
  }, []);

  const handleSave = async (category: string, settingsObj: any) => {
    setSaving(true);
    setStatusMsg(null);
    try {
      await api.put('/system/settings', {
        category: category.toUpperCase(),
        settings: settingsObj
      });
      setStatusMsg({ text: `${category} settings saved and active in engine.`, type: 'success' });
    } catch (err: any) {
      setStatusMsg({ text: 'Failed to update system settings', type: 'error' });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">System Settings & Algorithm Calibration</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Configure computer vision thresholds, risk scoring weights, circular RAM buffer, and retention policies.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchSettings}
            className="p-2 rounded border border-border bg-surface text-text-secondary hover:text-text-primary"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {statusMsg && (
        <div className={`p-3 rounded text-xs flex items-center gap-2 border ${
          statusMsg.type === 'success'
            ? 'bg-status-success-bg text-status-success border-status-success/30'
            : 'bg-status-critical-bg text-status-critical border-status-critical/30'
        }`}>
          {statusMsg.type === 'success' ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertCircle className="w-4 h-4 shrink-0" />}
          <span>{statusMsg.text}</span>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-border space-x-1 text-xs">
        {[
          { key: 'behaviour', label: 'Behaviour Analysis Rules' },
          { key: 'risk', label: 'Risk Scoring Weights (R_d)' },
          { key: 'processing', label: 'Video Processing & Buffer' },
          { key: 'evidence', label: 'Evidence & Retention' },
          { key: 'general', label: 'General System' },
        ].map((tab) => (
          <button
            key={tab.key}
            onClick={() => setActiveTab(tab.key as any)}
            className={`py-2 px-4 font-semibold border-b-2 transition-colors ${
              activeTab === tab.key
                ? 'border-primary text-primary bg-surface'
                : 'border-transparent text-text-secondary hover:text-text-primary'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab Contents */}
      <div className="bg-surface rounded border border-border p-6 shadow-sm">
        {/* BEHAVIOUR RULES */}
        {activeTab === 'behaviour' && (
          <div className="space-y-4 max-w-2xl text-xs">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-text-primary">Explainable Behaviour Parameters</h3>
              <p className="text-text-secondary text-[11px] mt-0.5">
                Configure angles, durations, and temporal windows for suspicious pattern identification.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Head Yaw Turn Threshold (Degrees)
                </label>
                <input
                  type="number"
                  step="1"
                  value={behaviour.head_yaw_threshold || 28}
                  onChange={(e) => setBehaviour({ ...behaviour, head_yaw_threshold: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Angle to trigger peeking flag</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Min Head Turn Duration (Seconds)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={behaviour.min_head_turn_duration_sec || 1.0}
                  onChange={(e) => setBehaviour({ ...behaviour, min_head_turn_duration_sec: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Excludes momentary normal glances</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Hand-Under-Desk Duration (Seconds)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={behaviour.hand_drop_duration_sec || 1.5}
                  onChange={(e) => setBehaviour({ ...behaviour, hand_drop_duration_sec: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Concealed hand threshold</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Sliding Evaluation Window (Seconds)
                </label>
                <input
                  type="number"
                  step="1"
                  value={behaviour.sliding_window_sec || 15}
                  onChange={(e) => setBehaviour({ ...behaviour, sliding_window_sec: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Historical sliding time window</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Consecutive Persistence Frames
                </label>
                <input
                  type="number"
                  step="1"
                  value={behaviour.persistence_frames || 3}
                  onChange={(e) => setBehaviour({ ...behaviour, persistence_frames: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Prevents single-frame false alarms</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Alert Suppression Cooldown (Seconds)
                </label>
                <input
                  type="number"
                  step="1"
                  value={behaviour.alert_cooldown_sec || 10}
                  onChange={(e) => setBehaviour({ ...behaviour, alert_cooldown_sec: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Suppresses duplicate alert spam</span>
              </div>
            </div>

            <div className="pt-4 border-t border-border flex justify-end">
              <button
                onClick={() => handleSave('behaviour', behaviour)}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white font-semibold transition-colors shadow-sm"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Behaviour Settings</span>
              </button>
            </div>
          </div>
        )}

        {/* RISK SCORING WEIGHTS */}
        {activeTab === 'risk' && (
          <div className="space-y-4 max-w-2xl text-xs">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-text-primary">Risk Scoring Formula Calibration</h3>
              <p className="text-text-secondary text-[11px] mt-0.5 font-mono">
                Formula: R_d = w_h &bull; P_d + w_m &bull; H_d + w_r &bull; A_d + w_o &bull; O_d
              </p>
            </div>

            <div className="p-3 bg-[#EAEFF1] rounded border border-border text-[11px] text-text-secondary leading-relaxed mb-4">
              <strong>Notice on Empirical Validation:</strong> The weights below represent experimental development defaults clearly designated as unvalidated per Section 14 guidelines, allowing institutional calibration to your hall ergonomics.
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Head Peeking Weight (w_h)
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.weight_head || 0.35}
                  onChange={(e) => setRisk({ ...risk, weight_head: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Hand-Under-Desk Weight (w_m)
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.weight_hand || 0.25}
                  onChange={(e) => setRisk({ ...risk, weight_hand: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Neighbour Reach Weight (w_r)
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.weight_reach || 0.40}
                  onChange={(e) => setRisk({ ...risk, weight_reach: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Prohibited Object Weight (w_o)
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.weight_obj || 0.60}
                  onChange={(e) => setRisk({ ...risk, weight_obj: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Elevated Risk Threshold
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.elevated_thresh || 0.45}
                  onChange={(e) => setRisk({ ...risk, elevated_thresh: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono text-status-warning font-bold"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Active Alert Threshold
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={risk.alert_thresh || 0.70}
                  onChange={(e) => setRisk({ ...risk, alert_thresh: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono text-status-critical font-bold"
                />
              </div>
            </div>

            <div className="pt-4 border-t border-border flex justify-end">
              <button
                onClick={() => handleSave('risk', risk)}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white font-semibold transition-colors shadow-sm"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Risk Calibration</span>
              </button>
            </div>
          </div>
        )}

        {/* PROCESSING & BUFFER */}
        {activeTab === 'processing' && (
          <div className="space-y-4 max-w-2xl text-xs">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-text-primary">Video Ingestion & Volatile RAM Buffer</h3>
              <p className="text-text-secondary text-[11px] mt-0.5">
                Dynamic frame skipping and fixed-size RAM ring buffer settings. Ordinary frames are never saved to disk.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Max RAM Buffer Capacity (Frames)
                </label>
                <input
                  type="number"
                  step="10"
                  value={processing.max_buffer_frames || 150}
                  onChange={(e) => setProcessing({ ...processing, max_buffer_frames: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">~5 seconds volatile ring buffer at 30 FPS</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Object Detection Confidence
                </label>
                <input
                  type="number"
                  step="0.05"
                  value={processing.detection_confidence || 0.40}
                  onChange={(e) => setProcessing({ ...processing, detection_confidence: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">YOLOv8-Nano threshold</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Frame Skip Interval Minimum
                </label>
                <input
                  type="number"
                  step="1"
                  value={processing.frame_skip_min || 1}
                  onChange={(e) => setProcessing({ ...processing, frame_skip_min: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">High-motion scenario interval</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Frame Skip Interval Maximum
                </label>
                <input
                  type="number"
                  step="1"
                  value={processing.frame_skip_max || 6}
                  onChange={(e) => setProcessing({ ...processing, frame_skip_max: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Low-motion static scenario interval</span>
              </div>
            </div>

            <div className="pt-4 border-t border-border flex justify-end">
              <button
                onClick={() => handleSave('processing', processing)}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white font-semibold transition-colors shadow-sm"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Ingestion Settings</span>
              </button>
            </div>
          </div>
        )}

        {/* EVIDENCE & RETENTION */}
        {activeTab === 'evidence' && (
          <div className="space-y-4 max-w-2xl text-xs">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-text-primary">Evidence Capture & Institutional Retention</h3>
              <p className="text-text-secondary text-[11px] mt-0.5">
                Configure event-triggered evidence clips and automated file retention policies.
              </p>
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Clip Pre-Roll Duration (Seconds)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={evidence.clip_duration_before || 2.0}
                  onChange={(e) => setEvidence({ ...evidence, clip_duration_before: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Seconds pulled from RAM before alert trigger</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Clip Post-Roll Duration (Seconds)
                </label>
                <input
                  type="number"
                  step="0.5"
                  value={evidence.clip_duration_after || 2.0}
                  onChange={(e) => setEvidence({ ...evidence, clip_duration_after: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Seconds recorded after alert trigger</span>
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Evidence Retention Period (Days)
                </label>
                <input
                  type="number"
                  step="1"
                  value={evidence.retention_days || 30}
                  onChange={(e) => setEvidence({ ...evidence, retention_days: Number(e.target.value) })}
                  className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
                />
                <span className="text-[10px] text-text-muted mt-0.5 block">Evidence files purged after this period. Database records kept.</span>
              </div>
            </div>

            <div className="pt-4 border-t border-border flex justify-end">
              <button
                onClick={() => handleSave('evidence', evidence)}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white font-semibold transition-colors shadow-sm"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save Retention Policy</span>
              </button>
            </div>
          </div>
        )}

        {/* GENERAL */}
        {activeTab === 'general' && (
          <div className="space-y-4 max-w-2xl text-xs">
            <div className="mb-4">
              <h3 className="text-sm font-semibold text-text-primary">General Platform Configuration</h3>
              <p className="text-text-secondary text-[11px] mt-0.5">
                Local deployment naming and network address.
              </p>
            </div>

            <div>
              <label className="block font-semibold text-text-primary mb-1">
                Institutional Application Name
              </label>
              <input
                type="text"
                value={general.app_name || 'IVA-Guard'}
                onChange={(e) => setGeneral({ ...general, app_name: e.target.value })}
                className="w-full p-2 rounded border border-border bg-background focus:outline-none"
              />
            </div>

            <div className="pt-4 border-t border-border flex justify-end">
              <button
                onClick={() => handleSave('general', general)}
                disabled={saving}
                className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white font-semibold transition-colors shadow-sm"
              >
                <Save className="w-3.5 h-3.5" />
                <span>Save General Settings</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
