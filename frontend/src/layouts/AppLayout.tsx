import React, { useEffect, useState } from 'react';
import { Outlet, Navigate } from 'react-router-dom';
import { Sidebar } from '../components/Sidebar';
import { Header } from '../components/Header';
import { useAuth } from '../contexts/AuthContext';
import { AlertTriangle, X } from 'lucide-react';

export const AppLayout: React.FC = () => {
  const { isAuthenticated, user } = useAuth();
  const [toastAlert, setToastAlert] = useState<any>(null);

  useEffect(() => {
    if (!isAuthenticated) return;

    // Connect to WebSocket alerts stream
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.hostname}:8000/ws/alerts`;
    let ws: WebSocket | null = null;
    let reconnectTimeout: any = null;

    const connect = () => {
      ws = new WebSocket(wsUrl);

      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data.type === 'NEW_ALERT') {
            setToastAlert(data);
            // Auto dismiss toast after 6 seconds
            setTimeout(() => {
              setToastAlert((prev: any) => (prev?.event_id === data.event_id ? null : prev));
            }, 6000);
          }
        } catch (e) {
          console.error('Error parsing WS message', e);
        }
      };

      ws.onclose = () => {
        reconnectTimeout = setTimeout(connect, 3000);
      };

      ws.onerror = () => {
        if (ws) ws.close();
      };
    };

    connect();

    return () => {
      if (reconnectTimeout) clearTimeout(reconnectTimeout);
      if (ws) ws.close();
    };
  }, [isAuthenticated]);

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="flex h-screen bg-background overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Header />
        <main className="flex-1 overflow-y-auto p-6">
          <Outlet />
        </main>
      </div>

      {/* Real-time alert notification toast */}
      {toastAlert && (
        <div className="fixed bottom-6 right-6 z-50 bg-surface border-l-4 border-status-critical shadow-2xl p-4 rounded border border-border max-w-sm animate-in slide-in-from-bottom-5">
          <div className="flex items-start justify-between gap-3">
            <div className="flex items-center gap-2 text-status-critical font-semibold text-xs tracking-wider uppercase">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>Real-Time Alert Triggered</span>
            </div>
            <button
              onClick={() => setToastAlert(null)}
              className="text-text-muted hover:text-text-primary"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
          <div className="mt-2 text-xs font-medium text-text-primary">
            {toastAlert.event_type.replace(/_/g, ' ')} detected at <span className="font-bold underline">{toastAlert.desk_id}</span>
          </div>
          <div className="mt-1 text-[11px] text-text-secondary font-mono">
            Risk: R_d = {toastAlert.risk_score} | Hall Cam #{toastAlert.camera_id}
          </div>
        </div>
      )}
    </div>
  );
};
