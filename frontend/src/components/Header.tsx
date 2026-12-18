import React, { useState, useEffect } from 'react';
import { Bell, LogOut, User as UserIcon, Shield } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';

export const Header: React.FC = () => {
  const { user, logout } = useAuth();
  const [currentDateTime, setCurrentDateTime] = useState<string>('');

  useEffect(() => {
    const updateTime = () => {
      const now = new Date();
      setCurrentDateTime(now.toLocaleDateString('en-GB', {
        weekday: 'short',
        day: '2-digit',
        month: 'short',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
        hour12: false
      }));
    };
    updateTime();
    const interval = setInterval(updateTime, 1000);
    return () => clearInterval(interval);
  }, []);

  return (
    <header className="h-14 bg-surface border-b border-border px-6 flex items-center justify-between shrink-0 select-none">
      {/* Hall & Time Context */}
      <div className="flex items-center gap-4 text-xs">
        <div className="flex items-center gap-1.5 text-text-secondary font-mono">
          <span className="w-2 h-2 rounded-full bg-status-success animate-pulse"></span>
          <span>{currentDateTime}</span>
        </div>
        <div className="h-4 w-[1px] bg-border"></div>
        <div className="text-text-secondary">
          Platform Mode: <span className="font-semibold text-text-primary">Institutional Examination Monitor</span>
        </div>
      </div>

      {/* Account Info and Actions */}
      <div className="flex items-center gap-4">
        <div className="flex items-center gap-3 pr-2">
          <div className="w-8 h-8 rounded-full bg-[#EAEFF1] border border-border flex items-center justify-center text-primary font-bold text-xs">
            {user?.name?.charAt(0) || 'U'}
          </div>
          <div className="text-left">
            <div className="text-xs font-semibold text-text-primary leading-tight">{user?.name}</div>
            <div className="text-[11px] text-text-secondary">{user?.email}</div>
          </div>
        </div>

        <button
          onClick={logout}
          title="Sign Out"
          className="flex items-center gap-1.5 px-3 py-1.5 rounded text-xs font-medium text-text-secondary hover:text-status-critical hover:bg-status-critical-bg border border-border hover:border-status-critical/30 transition-colors"
        >
          <LogOut className="w-3.5 h-3.5" />
          <span>Logout</span>
        </button>
      </div>
    </header>
  );
};
