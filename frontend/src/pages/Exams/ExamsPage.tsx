import React, { useState, useEffect } from 'react';
import { Plus, Play, Square, CalendarCheck, Clock, Building, Users, AlertCircle, RefreshCw } from 'lucide-react';
import api from '../../services/api';
import { useAuth } from '../../contexts/AuthContext';
import { StatusBadge } from '../../components/StatusBadge';
import { Exam } from '../../types';

export const ExamsPage: React.FC = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'ADMINISTRATOR';

  const [exams, setExams] = useState<Exam[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [modalOpen, setModalOpen] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  // Form fields
  const [hall, setHall] = useState('Examination Hall A-101');
  const [examName, setExamName] = useState('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');

  const fetchExams = async () => {
    try {
      setLoading(true);
      const res = await api.get('/exams');
      setExams(res.data);
    } catch (e: any) {
      console.error('Failed to load exams', e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchExams();
  }, []);

  const handleCreateExam = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await api.post('/exams', {
        hall,
        exam_name: examName,
        start_time: new Date(startTime).toISOString(),
        end_time: new Date(endTime).toISOString(),
        assigned_invigilators: []
      });
      setSuccessMsg('Examination session registered successfully.');
      setModalOpen(false);
      setExamName('');
      fetchExams();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to create exam');
    }
  };

  const handleStartMonitoring = async (examId: number) => {
    setError(null);
    setSuccessMsg(null);
    try {
      await api.post(`/exams/${examId}/start`);
      setSuccessMsg(`Monitoring successfully started for Exam #${examId}`);
      fetchExams();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to start monitoring session');
    }
  };

  const handleStopMonitoring = async (examId: number) => {
    setError(null);
    setSuccessMsg(null);
    try {
      await api.post(`/exams/${examId}/stop`);
      setSuccessMsg(`Monitoring stopped for Exam #${examId}`);
      fetchExams();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to stop monitoring');
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold text-text-primary tracking-tight">Examination Session Management</h1>
          <p className="text-xs text-text-secondary mt-0.5">
            Schedule, configure, and initialize automated computer vision monitoring sessions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={fetchExams}
            className="p-2 rounded border border-border bg-surface text-text-secondary hover:text-text-primary"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          {isAdmin && (
            <button
              onClick={() => {
                setError(null);
                setModalOpen(true);
              }}
              className="flex items-center gap-2 px-3 py-2 rounded bg-primary hover:bg-primary-hover text-white text-xs font-semibold transition-colors shadow-sm"
            >
              <Plus className="w-4 h-4" />
              <span>Schedule Examination</span>
            </button>
          )}
        </div>
      </div>

      {error && (
        <div className="p-3 bg-status-critical-bg text-status-critical text-xs rounded border border-status-critical/30 flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {successMsg && (
        <div className="p-3 bg-status-success-bg text-status-success text-xs rounded border border-status-success/30 flex items-center gap-2">
          <CalendarCheck className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Examination Sessions Table */}
      <div className="bg-surface rounded border border-border shadow-sm overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="bg-background border-b border-border text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                <th className="py-3 px-4">Exam ID</th>
                <th className="py-3 px-4">Examination Title</th>
                <th className="py-3 px-4">Hall</th>
                <th className="py-3 px-4">Scheduled Window</th>
                <th className="py-3 px-4">Cameras</th>
                <th className="py-3 px-4">Configured Desks</th>
                <th className="py-3 px-4">Total Alerts</th>
                <th className="py-3 px-4">Status</th>
                {isAdmin && <th className="py-3 px-4 text-right">Actions</th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {exams.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-8 text-center text-text-muted">
                    No examination sessions found.
                  </td>
                </tr>
              ) : (
                exams.map((exam) => (
                  <tr key={exam.exam_id} className="hover:bg-background/40">
                    <td className="py-3 px-4 font-mono font-medium text-text-primary">#{exam.exam_id}</td>
                    <td className="py-3 px-4 font-semibold text-text-primary">{exam.exam_name}</td>
                    <td className="py-3 px-4 text-text-secondary">{exam.hall}</td>
                    <td className="py-3 px-4 font-mono text-[11px] text-text-secondary">
                      {new Date(exam.start_time).toLocaleDateString()} {new Date(exam.start_time).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})} - {new Date(exam.end_time).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
                    </td>
                    <td className="py-3 px-4 font-mono">{exam.camera_count}</td>
                    <td className="py-3 px-4 font-mono">{exam.desk_count}</td>
                    <td className="py-3 px-4 font-mono font-semibold text-status-critical">{exam.alert_count}</td>
                    <td className="py-3 px-4">
                      <StatusBadge status={exam.status} size="sm" />
                    </td>
                    {isAdmin && (
                      <td className="py-3 px-4 text-right">
                        {exam.status === 'Monitoring' ? (
                          <button
                            onClick={() => handleStopMonitoring(exam.exam_id)}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-[#B64D4D] hover:bg-[#9E3E3E] text-white text-[11px] font-semibold transition-colors"
                          >
                            <Square className="w-3 h-3" />
                            <span>Stop</span>
                          </button>
                        ) : (
                          <button
                            onClick={() => handleStartMonitoring(exam.exam_id)}
                            disabled={exam.status === 'Completed'}
                            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded bg-primary hover:bg-primary-hover disabled:opacity-50 text-white text-[11px] font-semibold transition-colors"
                          >
                            <Play className="w-3 h-3" />
                            <span>Start Monitoring</span>
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Schedule Exam Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-[1px]">
          <div className="bg-surface rounded border border-border w-full max-w-lg p-6 shadow-xl">
            <h3 className="text-base font-bold text-text-primary mb-1">
              Schedule New Examination Session
            </h3>
            <p className="text-xs text-text-secondary mb-4">
              Enter exam details, examination hall, and scheduled timing.
            </p>

            <form onSubmit={handleCreateExam} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Examination Name / Course Code
                </label>
                <input
                  type="text"
                  required
                  value={examName}
                  onChange={(e) => setExamName(e.target.value)}
                  placeholder="e.g. End-Semester: CS-401 Distributed Systems"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              <div>
                <label className="block font-semibold text-text-primary mb-1">
                  Examination Hall / Room
                </label>
                <input
                  type="text"
                  required
                  value={hall}
                  onChange={(e) => setHall(e.target.value)}
                  placeholder="e.g. Examination Hall B-204"
                  className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-semibold text-text-primary mb-1">
                    Start Time
                  </label>
                  <input
                    type="datetime-local"
                    required
                    value={startTime}
                    onChange={(e) => setStartTime(e.target.value)}
                    className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none font-mono"
                  />
                </div>
                <div>
                  <label className="block font-semibold text-text-primary mb-1">
                    Expected End Time
                  </label>
                  <input
                    type="datetime-local"
                    required
                    value={endTime}
                    onChange={(e) => setEndTime(e.target.value)}
                    className="w-full p-2.5 rounded border border-border bg-background focus:border-primary focus:outline-none font-mono"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-border">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="px-3 py-1.5 rounded text-xs text-text-secondary bg-[#EAEFF1] hover:bg-[#DDE4E7]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded text-xs font-semibold text-white bg-primary hover:bg-primary-hover"
                >
                  Create Examination
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
