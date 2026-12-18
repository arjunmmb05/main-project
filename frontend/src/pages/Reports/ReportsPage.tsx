import React, { useState, useEffect } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell
} from 'recharts';
import {
  BarChart3,
  Download,
  Calendar,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Printer,
  RefreshCw
} from 'lucide-react';
import api from '../../services/api';
import { Exam } from '../../types';

const COLORS = ['#344B5B', '#43836A', '#C28A36', '#B64D4D', '#687B82', '#8297A6'];

export const ReportsPage: React.FC = () => {
  const [exams, setExams] = useState<Exam[]>([]);
  const [selectedExamId, setSelectedExamId] = useState<number | ''>('');
  const [summary, setSummary] = useState<any>(null);
  const [eventAnalytics, setEventAnalytics] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const fetchExams = async () => {
    try {
      const res = await api.get('/exams');
      setExams(res.data);
      if (res.data.length > 0 && selectedExamId === '') {
        setSelectedExamId(res.data[0].exam_id);
      }
    } catch (e) {
      console.error('Failed to load exams', e);
    }
  };

  const fetchReports = async (examId: number | '') => {
    try {
      setLoading(true);
      const analyticsUrl = examId ? `/reports/events?exam_id=${examId}` : '/reports/events';
      const summaryUrl = examId ? `/reports/exam/${examId}` : (exams[0] ? `/reports/exam/${exams[0].exam_id}` : null);

      const [eventsRes, summaryRes] = await Promise.all([
        api.get(analyticsUrl),
        summaryUrl ? api.get(summaryUrl) : Promise.resolve({ data: null })
      ]);

      setEventAnalytics(eventsRes.data);
      setSummary(summaryRes.data);
    } catch (e) {
      console.error('Failed to load reports', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchExams();
  }, []);

  useEffect(() => {
    if (selectedExamId !== '') {
      fetchReports(selectedExamId);
    }
  }, [selectedExamId]);

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Institutional Examination Analytics</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Statistical breakdown of visual suspicious signals, desk distributions, and invigilator review actions.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Exam Filter */}
          <select
            value={selectedExamId}
            onChange={(e) => setSelectedExamId(e.target.value ? Number(e.target.value) : '')}
            className="text-xs py-2 px-3 rounded border border-border bg-surface font-semibold text-text-primary focus:outline-none"
          >
            <option value="">All Examinations Combined</option>
            {exams.map((ex) => (
              <option key={ex.exam_id} value={ex.exam_id}>
                #{ex.exam_id} - {ex.exam_name}
              </option>
            ))}
          </select>

          <button
            onClick={() => window.print()}
            className="flex items-center gap-1.5 px-3 py-2 rounded border border-border bg-surface hover:bg-background text-xs font-semibold text-text-secondary transition-colors"
          >
            <Printer className="w-3.5 h-3.5" />
            <span>Print Report</span>
          </button>

          <a
            href={`http://localhost:8000/api/reports/export/csv${selectedExamId ? `?exam_id=${selectedExamId}` : ''}`}
            download
            className="flex items-center gap-1.5 px-4 py-2 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold shadow-sm transition-colors"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export CSV</span>
          </a>
        </div>
      </div>

      {/* Summary KPI Cards */}
      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Session Name</span>
            <div className="text-xs font-bold text-text-primary truncate mt-1">{summary.exam_name}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">{summary.hall}</div>
          </div>

          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Desks Monitored</span>
            <div className="text-xl font-bold text-text-primary mt-1">{summary.total_monitored_desks}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">{summary.cameras_count} Cameras</div>
          </div>

          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Total Alerts</span>
            <div className="text-xl font-bold text-text-primary mt-1">{summary.total_alerts}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">Average R_d: {summary.average_risk_score}</div>
          </div>

          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Pending Review</span>
            <div className="text-xl font-bold text-status-warning mt-1">{summary.pending_alerts}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">Awaiting invigilator</div>
          </div>

          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Reviewed Alerts</span>
            <div className="text-xl font-bold text-status-success mt-1">{summary.reviewed_alerts}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">Confirmed incidents</div>
          </div>

          <div className="bg-surface rounded border border-border p-3.5 shadow-sm">
            <span className="text-[10px] text-text-muted uppercase tracking-wider block font-medium">Dismissed Alerts</span>
            <div className="text-xl font-bold text-text-muted mt-1">{summary.dismissed_alerts}</div>
            <div className="text-[10px] text-text-secondary mt-0.5">False alarms noted</div>
          </div>
        </div>
      )}

      {/* Analytics Visualizations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Events By Type Bar Chart */}
        <div className="bg-surface rounded border border-border shadow-sm p-5">
          <div className="flex items-center gap-2 mb-4 pb-2 border-b border-border">
            <BarChart3 className="w-4 h-4 text-primary" />
            <h2 className="text-sm font-semibold text-text-primary">Suspicious Event Type Breakdown</h2>
          </div>

          <div className="h-64">
            {eventAnalytics?.events_by_type?.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={eventAnalytics.events_by_type}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAEFF1" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} stroke="#66717B" />
                  <YAxis tick={{ fontSize: 10 }} stroke="#66717B" allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#FFFFFF', borderColor: '#DCE1E3', fontSize: '11px' }}
                  />
                  <Bar dataKey="count" fill="#344B5B" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-text-muted">
                No events recorded for this session.
              </div>
            )}
          </div>
        </div>

        {/* Risk Score Distribution */}
        <div className="bg-surface rounded border border-border shadow-sm p-5">
          <div className="flex items-center gap-2 mb-4 pb-2 border-b border-border">
            <AlertTriangle className="w-4 h-4 text-primary" />
            <h2 className="text-sm font-semibold text-text-primary">Risk Score (R_d) Severity Distribution</h2>
          </div>

          <div className="h-64">
            {eventAnalytics?.risk_distribution?.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={eventAnalytics.risk_distribution}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAEFF1" />
                  <XAxis dataKey="range" tick={{ fontSize: 10 }} stroke="#66717B" />
                  <YAxis tick={{ fontSize: 10 }} stroke="#66717B" allowDecimals={false} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#FFFFFF', borderColor: '#DCE1E3', fontSize: '11px' }}
                  />
                  <Bar dataKey="count" fill="#B64D4D" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-text-muted">
                No risk scores evaluated yet.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Desk Frequency & Review Status Split */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Events by Desk (2 cols) */}
        <div className="lg:col-span-2 bg-surface rounded border border-border shadow-sm p-5">
          <h2 className="text-sm font-semibold text-text-primary mb-4 pb-2 border-b border-border">
            Alert Frequency Across Examination Desks
          </h2>

          <div className="h-60">
            {eventAnalytics?.events_by_desk?.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={eventAnalytics.events_by_desk}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#EAEFF1" />
                  <XAxis dataKey="desk" tick={{ fontSize: 11 }} stroke="#66717B" />
                  <YAxis tick={{ fontSize: 11 }} stroke="#66717B" allowDecimals={false} />
                  <Tooltip contentStyle={{ fontSize: '11px' }} />
                  <Bar dataKey="count" fill="#687B82" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="h-full flex items-center justify-center text-xs text-text-muted">
                No desk activity logged.
              </div>
            )}
          </div>
        </div>

        {/* Review Outcome Split (1 col) */}
        <div className="bg-surface rounded border border-border shadow-sm p-5 flex flex-col">
          <h2 className="text-sm font-semibold text-text-primary mb-4 pb-2 border-b border-border">
            Review Determinations
          </h2>

          <div className="flex-1 flex items-center justify-center">
            {eventAnalytics?.events_by_status?.length > 0 ? (
              <ResponsiveContainer width="100%" height={220}>
                <PieChart>
                  <Pie
                    data={eventAnalytics.events_by_status}
                    dataKey="count"
                    nameKey="status"
                    cx="50%"
                    cy="50%"
                    outerRadius={75}
                    label={({ name, percent }: any) => `${name ? String(name).replace('_', ' ') : ''} (${(((percent as number) || 0) * 100).toFixed(0)}%)`}
                    labelLine={false}
                  >
                    <Cell fill="#C28A36" />
                    <Cell fill="#43836A" />
                    <Cell fill="#8D98A1" />
                  </Pie>
                  <Tooltip contentStyle={{ fontSize: '11px' }} />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="text-xs text-text-muted">No review records.</div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
