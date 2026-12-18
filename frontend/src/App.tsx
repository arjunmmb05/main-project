import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './contexts/AuthContext';
import { AppLayout } from './layouts/AppLayout';

import { LoginPage } from './pages/Login/LoginPage';
import { OverviewPage } from './pages/Overview/OverviewPage';
import { LiveMonitoringPage } from './pages/Monitoring/LiveMonitoringPage';
import { ExamsPage } from './pages/Exams/ExamsPage';
import { CamerasPage } from './pages/Cameras/CamerasPage';
import { ROIDeskPage } from './pages/ROIConfiguration/ROIDeskPage';
import { AlertsPage } from './pages/Alerts/AlertsPage';
import { EvidencePage } from './pages/Evidence/EvidencePage';
import { ReportsPage } from './pages/Reports/ReportsPage';
import { PerformancePage } from './pages/Performance/PerformancePage';
import { UsersPage } from './pages/Users/UsersPage';
import { SettingsPage } from './pages/Settings/SettingsPage';
import { LogsPage } from './pages/Logs/LogsPage';

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public Login Route */}
          <Route path="/login" element={<LoginPage />} />

          {/* Protected Institutional Routes */}
          <Route element={<AppLayout />}>
            <Route path="/overview" element={<OverviewPage />} />
            <Route path="/monitoring" element={<LiveMonitoringPage />} />
            <Route path="/exams" element={<ExamsPage />} />
            <Route path="/cameras" element={<CamerasPage />} />
            <Route path="/roi" element={<ROIDeskPage />} />
            <Route path="/alerts" element={<AlertsPage />} />
            <Route path="/evidence" element={<EvidencePage />} />
            <Route path="/reports" element={<ReportsPage />} />
            <Route path="/performance" element={<PerformancePage />} />
            <Route path="/users" element={<UsersPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="/logs" element={<LogsPage />} />
          </Route>

          {/* Default Redirect */}
          <Route path="*" element={<Navigate to="/overview" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;
