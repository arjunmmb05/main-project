import React, { useState, useEffect } from 'react';
import {
  AlertTriangle,
  Search,
  Filter,
  CheckCircle2,
  XCircle,
  Eye,
  ArrowRight,
  Download,
  Calendar,
  X
} from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { StatusBadge } from '../../components/StatusBadge';
import { EventAlert } from '../../types';

export const AlertsPage: React.FC = () => {
  const { user, token } = useAuth();
  const isInvigilator = user?.role === 'INVIGILATOR';

  const [alerts, setAlerts] = useState<EventAlert[]>([]);
  const [total, setTotal] = useState<number>(0);
  const [page, setPage] = useState<number>(1);
  const [pages, setPages] = useState<number>(1);
  const [loading, setLoading] = useState<boolean>(true);

  // Filters
  const [eventTypeFilter, setEventTypeFilter] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [deskFilter, setDeskFilter] = useState<string>('');
  const [minRisk, setMinRisk] = useState<string>('');

  // Selected Detail Modal
  const [detailAlert, setDetailAlert] = useState<EventAlert | null>(null);

  // Review / Dismiss Modal
  const [actionAlert, setActionAlert] = useState<EventAlert | null>(null);
  const [actionType, setActionType] = useState<'REVIEW' | 'DISMISS' | null>(null);
  const [actionNote, setActionNote] = useState<string>('');
  const [actionError, setActionError] = useState<string | null>(null);

  const fetchAlerts = async () => {
    try {
      setLoading(true);
      const params = new URLSearchParams();
      params.append('page', page.toString());
      params.append('limit', '15');
      if (eventTypeFilter) params.append('event_type', eventTypeFilter);
      if (statusFilter) params.append('status', statusFilter);
      if (deskFilter) params.append('desk_id', deskFilter);
      if (minRisk) params.append('min_risk', minRisk);

      const res = await api.get(`/events?${params.toString()}`);
      setAlerts(res.data.items || []);
      setTotal(res.data.total || 0);
      setPages(res.data.pages || 1);
    } catch (e) {
      console.error('Error fetching alerts', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, [page, eventTypeFilter, statusFilter, deskFilter, minRisk]);

  const handleActionSubmit = async () => {
    if (!actionAlert || !actionType) return;
    setActionError(null);
    try {
      if (actionType === 'REVIEW') {
        await api.post(`/events/${actionAlert.event_id}/review`, { notes: actionNote });
      } else {
        if (!actionNote.trim()) {
          setActionError('Dismissal reason is required.');
          return;
        }
        await api.post(`/events/${actionAlert.event_id}/dismiss`, { reason: actionNote });
      }
      setActionAlert(null);
      setActionType(null);
      setActionNote('');
      fetchAlerts();
    } catch (err: any) {
      setActionError(err.response?.data?.detail || 'Operation failed');
    }
  };

  return (
    <div className="space-y-5">
      {/* Top Banner */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Alerts & Suspicious Events Log</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Audit trail of behavioural indicators, risk scores, and invigilator review determinations.
          </p>
        </div>

        <a
          href="http://localhost:8000/api/reports/export/csv"
          download
          className="flex items-center gap-2 px-3 py-1.5 rounded border border-border bg-surface text-text-secondary hover:text-text-primary text-xs font-semibold hover:bg-background transition-colors"
        >
          <Download className="w-3.5 h-3.5" />
          <span>Export Audit CSV</span>
        </a>
      </div>

      {/* Filter Toolbar */}
      <div className="bg-surface rounded border border-border p-3.5 shadow-sm grid grid-cols-1 md:grid-cols-4 gap-3 text-xs">
        <div>
          <label className="block text-[11px] font-semibold text-text-muted uppercase tracking-wider mb-1">
            Suspicious Event Type
          </label>
          <select
            value={eventTypeFilter}
            onChange={(e) => {
              setEventTypeFilter(e.target.value);
              setPage(1);
            }}
            className="w-full p-2 rounded border border-border bg-background focus:outline-none"
          >
            <option value="">All Event Types</option>
            <option value="REPEATED_PEEKING">Repeated Peeking</option>
            <option value="HAND_UNDER_DESK">Hand Under Desk</option>
            <option value="NEIGHBOUR_REACHING">Neighbour Reaching</option>
            <option value="POSSIBLE_CHIT_PASSING">Possible Chit Passing</option>
            <option value="POSSIBLE_HIDDEN_DEVICE">Possible Hidden Device</option>
            <option value="POSSIBLE_COMMUNICATION">Possible Communication</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold text-text-muted uppercase tracking-wider mb-1">
            Review Status
          </label>
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="w-full p-2 rounded border border-border bg-background focus:outline-none"
          >
            <option value="">All Statuses</option>
            <option value="PENDING_REVIEW">Pending Review</option>
            <option value="REVIEWED">Reviewed</option>
            <option value="DISMISSED">Dismissed</option>
          </select>
        </div>

        <div>
          <label className="block text-[11px] font-semibold text-text-muted uppercase tracking-wider mb-1">
            Desk Identifier
          </label>
          <input
            type="text"
            value={deskFilter}
            onChange={(e) => {
              setDeskFilter(e.target.value);
              setPage(1);
            }}
            placeholder="e.g. Desk 01"
            className="w-full p-2 rounded border border-border bg-background focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-[11px] font-semibold text-text-muted uppercase tracking-wider mb-1">
            Minimum Risk Score (R_d)
          </label>
          <input
            type="number"
            step="0.05"
            min="0"
            max="1"
            value={minRisk}
            onChange={(e) => {
              setMinRisk(e.target.value);
              setPage(1);
            }}
            placeholder="e.g. 0.60"
            className="w-full p-2 rounded border border-border bg-background focus:outline-none font-mono"
          />
        </div>
      </div>

      {/* Events Table */}
      <div className="bg-surface rounded border border-border shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-background border-b border-border text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                <th className="py-3 px-4">Event ID</th>
                <th className="py-3 px-4">Timestamp</th>
                <th className="py-3 px-4">Examination</th>
                <th className="py-3 px-4">Camera</th>
                <th className="py-3 px-4">Desk</th>
                <th className="py-3 px-4">Detected Behaviour</th>
                <th className="py-3 px-4">Risk Score</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {loading ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-text-muted">
                    Loading events record...
                  </td>
                </tr>
              ) : alerts.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-10 text-center text-text-muted">
                    No events matching current query filters.
                  </td>
                </tr>
              ) : (
                alerts.map((al) => (
                  <tr key={al.event_id} className="hover:bg-background/40">
                    <td className="py-3 px-4 font-mono font-medium text-text-primary">#{al.event_id}</td>
                    <td className="py-3 px-4 font-mono text-text-secondary text-[11px]">
                      {new Date(al.timestamp).toLocaleString()}
                    </td>
                    <td className="py-3 px-4 text-text-primary">{al.exam_name || `Exam #${al.exam_id}`}</td>
                    <td className="py-3 px-4 text-text-secondary">{al.camera_name || `Cam #${al.camera_id}`}</td>
                    <td className="py-3 px-4 font-bold text-primary">{al.desk_id}</td>
                    <td className="py-3 px-4 font-medium text-text-primary">{al.event_type.replace(/_/g, ' ')}</td>
                    <td className="py-3 px-4 font-mono font-bold text-status-critical">R_d = {al.risk_score}</td>
                    <td className="py-3 px-4">
                      <StatusBadge status={al.reviewed_status} size="sm" />
                    </td>
                    <td className="py-3 px-4 text-right space-x-1.5">
                      <button
                        onClick={() => setDetailAlert(al)}
                        className="p-1.5 rounded border border-border text-text-secondary hover:text-text-primary hover:bg-background"
                        title="View Detailed Evidence"
                      >
                        <Eye className="w-3.5 h-3.5" />
                      </button>

                      {al.reviewed_status === 'PENDING_REVIEW' && isInvigilator && (
                        <>
                          <button
                            onClick={() => {
                              setActionAlert(al);
                              setActionType('REVIEW');
                              setActionNote('');
                            }}
                            className="px-2 py-1 rounded bg-status-success text-white text-[10px] font-semibold hover:bg-[#376F59]"
                          >
                            Review
                          </button>
                          <button
                            onClick={() => {
                              setActionAlert(al);
                              setActionType('DISMISS');
                              setActionNote('');
                            }}
                            className="px-2 py-1 rounded bg-status-critical text-white text-[10px] font-semibold hover:bg-[#9E3E3E]"
                          >
                            Dismiss
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Footer */}
        <div className="p-3 border-t border-border bg-background/50 flex items-center justify-between text-xs text-text-secondary">
          <span>Showing page {page} of {pages} ({total} total alerts)</span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage(page - 1)}
              className="px-3 py-1 rounded border border-border bg-surface text-text-primary disabled:opacity-50"
            >
              Previous
            </button>
            <button
              disabled={page >= pages}
              onClick={() => setPage(page + 1)}
              className="px-3 py-1 rounded border border-border bg-surface text-text-primary disabled:opacity-50"
            >
              Next
            </button>
          </div>
        </div>
      </div>

      {/* Detailed Evidence Modal */}
      {detailAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 backdrop-blur-[1px] p-4">
          <div className="bg-surface rounded border border-border w-full max-w-2xl p-6 shadow-2xl animate-in zoom-in-95">
            <div className="flex items-center justify-between pb-3 border-b border-border mb-4">
              <div className="flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-status-warning" />
                <h3 className="text-base font-bold text-text-primary">
                  Event #{detailAlert.event_id} Detailed Evidence Record
                </h3>
              </div>
              <button onClick={() => setDetailAlert(null)} className="text-text-muted hover:text-text-primary">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4 text-xs">
              {/* Snapshot image */}
              <div className="aspect-video bg-black rounded overflow-hidden border border-border">
                <img
                  src={`http://localhost:8000/api/evidence/${detailAlert.event_id}/file?type=snapshot&token=${token || ''}`}
                  alt="Evidence snapshot"
                  className="w-full h-full object-cover"
                />
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 bg-background p-3 rounded border border-border">
                <div>
                  <span className="text-[10px] text-text-muted uppercase tracking-wider block">Desk</span>
                  <span className="font-bold text-primary">{detailAlert.desk_id}</span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase tracking-wider block">Activity</span>
                  <span className="font-medium text-text-primary">{detailAlert.event_type.replace(/_/g, ' ')}</span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase tracking-wider block">Risk Score</span>
                  <span className="font-mono font-bold text-status-critical">R_d = {detailAlert.risk_score}</span>
                </div>
                <div>
                  <span className="text-[10px] text-text-muted uppercase tracking-wider block">Status</span>
                  <StatusBadge status={detailAlert.reviewed_status} size="sm" />
                </div>
              </div>

              {/* Signals */}
              <div className="bg-background p-3 rounded border border-border">
                <div className="text-[10px] font-semibold text-text-muted uppercase tracking-wider mb-2">
                  Contributing Visual Features (Explainable Evidence)
                </div>
                <ul className="list-disc list-inside space-y-1 text-text-primary">
                  {detailAlert.signals && detailAlert.signals.length > 0 ? (
                    detailAlert.signals.map((s, idx) => <li key={idx}>{s}</li>)
                  ) : (
                    <li className="italic text-text-muted">No individual signal breakdown available</li>
                  )}
                </ul>
              </div>

              {detailAlert.review_notes && (
                <div className="bg-[#EAEFF1] p-3 rounded border border-border">
                  <div className="text-[10px] font-semibold text-text-muted uppercase tracking-wider mb-1">
                    Invigilator Review Notes
                  </div>
                  <div className="text-text-primary">{detailAlert.review_notes}</div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Review / Dismiss Action Modal */}
      {actionAlert && actionType && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px] p-4">
          <div className="bg-surface rounded border border-border w-full max-w-md p-6 shadow-xl">
            <h3 className="text-sm font-bold text-text-primary mb-1">
              {actionType === 'REVIEW' ? 'Review & Acknowledge Alert' : 'Dismiss Alert'} &bull; Event #{actionAlert.event_id}
            </h3>
            <p className="text-xs text-text-secondary mb-4">
              Desk: <span className="font-semibold text-text-primary">{actionAlert.desk_id}</span> ({actionAlert.event_type.replace(/_/g, ' ')})
            </p>

            {actionError && (
              <div className="p-2 mb-3 bg-status-critical-bg text-status-critical rounded border border-status-critical/30 text-xs">
                {actionError}
              </div>
            )}

            <label className="block text-xs font-semibold text-text-primary mb-1">
              {actionType === 'REVIEW' ? 'Invigilator Observation (Optional)' : 'Dismissal Justification (Required)'}
            </label>
            <textarea
              rows={3}
              value={actionNote}
              onChange={(e) => setActionNote(e.target.value)}
              placeholder={actionType === 'REVIEW' ? 'e.g. Verified student posture.' : 'e.g. Student adjusted spectacles. False alarm.'}
              className="w-full text-xs p-2.5 rounded border border-border bg-background focus:outline-none mb-4"
            />

            <div className="flex justify-end gap-2">
              <button
                onClick={() => setActionAlert(null)}
                className="px-3 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
              >
                Cancel
              </button>
              <button
                onClick={handleActionSubmit}
                className={`px-4 py-1.5 rounded text-xs font-semibold text-white ${
                  actionType === 'REVIEW' ? 'bg-status-success hover:bg-[#376F59]' : 'bg-status-critical hover:bg-[#9E3E3E]'
                }`}
              >
                {actionType === 'REVIEW' ? 'Submit Review' : 'Confirm Dismissal'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
