import React, { useState, useEffect } from 'react';
import {
  FolderArchive,
  Image as ImageIcon,
  Film,
  Trash2,
  Calendar,
  X,
  ExternalLink,
  AlertTriangle,
  Download
} from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { ConfirmModal } from '../../components/ConfirmModal';
import { EvidenceItem } from '../../types';

export const EvidencePage: React.FC = () => {
  const { user, token } = useAuth();
  const isAdmin = user?.role === 'ADMINISTRATOR';

  const [evidenceList, setEvidenceList] = useState<EvidenceItem[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [loading, setLoading] = useState<boolean>(true);

  // Type filter
  const [typeFilter, setTypeFilter] = useState<string>('');

  // Selected item for modal preview
  const [previewItem, setPreviewItem] = useState<EvidenceItem | null>(null);

  // Deletion modal
  const [deleteEvidenceId, setDeleteEvidenceId] = useState<number | null>(null);

  const fetchEvidence = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams();
      params.append('page', page.toString());
      params.append('limit', '18');
      if (typeFilter) params.append('evidence_type', typeFilter);

      const res = await api.get(`/evidence?${params.toString()}`);
      setEvidenceList(res.data.items || []);
      setTotal(res.data.total || 0);
    } catch (e) {
      console.error('Failed to load evidence', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchEvidence();
  }, [page, typeFilter]);

  const handleDeleteEvidence = async () => {
    if (!deleteEvidenceId) return;
    try {
      await api.delete(`/evidence/${deleteEvidenceId}`);
      setDeleteEvidenceId(null);
      fetchEvidence();
    } catch (e) {
      console.error('Failed to delete evidence file', e);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Secured Evidence Repository</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Event-triggered snapshots and circular-RAM extracted video clips strictly protected by institutional RBAC.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={typeFilter}
            onChange={(e) => {
              setTypeFilter(e.target.value);
              setPage(1);
            }}
            className="text-xs py-2 px-3 rounded border border-border bg-surface font-semibold text-text-primary focus:outline-none"
          >
            <option value="">All Evidence Types</option>
            <option value="SNAPSHOT">Snapshots (.jpg)</option>
            <option value="VIDEO_CLIP">Video Clips (.mp4)</option>
          </select>
        </div>
      </div>

      {/* Grid of Evidence Cards */}
      {loading ? (
        <div className="py-20 text-center text-xs text-text-muted">Loading evidence items...</div>
      ) : evidenceList.length === 0 ? (
        <div className="bg-surface rounded border border-border p-12 text-center text-xs text-text-muted shadow-sm">
          No stored evidence records found. Ordinary frames remain strictly in volatile RAM.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {evidenceList.map((item) => (
            <div
              key={item.evidence_id}
              className="bg-surface rounded border border-border overflow-hidden shadow-sm flex flex-col hover:border-primary/50 transition-colors"
            >
              {/* Thumbnail Area */}
              <div
                onClick={() => setPreviewItem(item)}
                className="relative aspect-video bg-black cursor-pointer group flex items-center justify-center overflow-hidden"
              >
                <img
                  src={`http://localhost:8000/api/evidence/${item.event_id}/file?type=${item.evidence_type === 'SNAPSHOT' ? 'snapshot' : 'clip'}&token=${token || ''}`}
                  alt="Evidence Thumbnail"
                  className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  onError={(e) => {
                    (e.target as HTMLElement).style.display = 'none';
                  }}
                />
                <div className="absolute top-2 left-2 bg-black/70 px-2 py-0.5 rounded text-[10px] font-mono text-white flex items-center gap-1.5">
                  {item.evidence_type === 'SNAPSHOT' ? (
                    <ImageIcon className="w-3 h-3 text-status-success" />
                  ) : (
                    <Film className="w-3 h-3 text-primary" />
                  )}
                  <span>{item.evidence_type}</span>
                </div>
                <div className="absolute bottom-2 right-2 bg-black/70 px-2 py-0.5 rounded text-[10px] font-mono text-white">
                  R_d = {item.risk_score}
                </div>
              </div>

              {/* Card Meta */}
              <div className="p-3 flex-1 text-xs space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-bold text-primary">{item.desk_id}</span>
                  <span className="font-mono text-[10px] text-text-muted">
                    {new Date(item.created_at).toLocaleTimeString()}
                  </span>
                </div>
                <div className="font-medium text-text-primary truncate">
                  {item.event_type.replace(/_/g, ' ')}
                </div>
                <div className="text-[11px] text-text-secondary truncate">
                  {item.exam_name}
                </div>
              </div>

              {/* Footer Actions */}
              <div className="px-3 py-2 border-t border-border bg-background/50 flex items-center justify-between text-xs">
                <button
                  onClick={() => setPreviewItem(item)}
                  className="text-primary hover:underline font-semibold text-[11px]"
                >
                  Inspect Evidence
                </button>

                {isAdmin && (
                  <button
                    onClick={() => setDeleteEvidenceId(item.evidence_id)}
                    className="p-1 rounded text-text-muted hover:text-status-critical hover:bg-status-critical-bg transition-colors"
                    title="Delete File (Audit Preserved)"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Inspect Preview Modal */}
      {previewItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-[1px] p-4">
          <div className="bg-surface rounded border border-border w-full max-w-3xl p-6 shadow-2xl">
            <div className="flex items-center justify-between pb-3 border-b border-border mb-4">
              <div>
                <h3 className="text-base font-bold text-text-primary">
                  Evidence File Preview &bull; Item #{previewItem.evidence_id}
                </h3>
                <span className="text-xs text-text-secondary">
                  Desk: {previewItem.desk_id} &bull; {previewItem.event_type.replace(/_/g, ' ')}
                </span>
              </div>
              <button onClick={() => setPreviewItem(null)} className="text-text-muted hover:text-text-primary">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="aspect-video bg-black rounded overflow-hidden border border-border mb-4 flex items-center justify-center">
              {previewItem.evidence_type === 'SNAPSHOT' ? (
                <img
                  src={`http://localhost:8000/api/evidence/${previewItem.event_id}/file?type=snapshot&token=${token || ''}`}
                  alt="Evidence"
                  className="w-full h-full object-contain"
                />
              ) : (
                <video
                  controls
                  autoPlay
                  src={`http://localhost:8000/api/evidence/${previewItem.event_id}/file?type=clip&token=${token || ''}`}
                  className="w-full h-full object-contain"
                />
              )}
            </div>

            <div className="flex justify-between items-center text-xs">
              <span className="font-mono text-text-secondary">
                File: {previewItem.file_name}
              </span>
              <a
                href={`http://localhost:8000/api/evidence/${previewItem.event_id}/file?type=${previewItem.evidence_type === 'SNAPSHOT' ? 'snapshot' : 'clip'}&download=true&token=${token || ''}`}
                download
                className="flex items-center gap-1.5 px-3 py-1.5 rounded bg-primary text-white font-semibold hover:bg-primary-hover"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Download Certified File</span>
              </a>
            </div>
          </div>
        </div>
      )}

      {/* Confirm Deletion Modal */}
      <ConfirmModal
        isOpen={deleteEvidenceId !== null}
        title="Institutional Policy Evidence Deletion"
        message="Are you sure you want to delete this evidence file from disk? Per institutional audit standards, the underlying Event record and metadata will be permanently preserved in the database."
        confirmLabel="Purge Evidence File"
        isDestructive={true}
        onConfirm={handleDeleteEvidence}
        onCancel={() => setDeleteEvidenceId(null)}
      />
    </div>
  );
};
