import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  LayoutDashboard,
  Video,
  CalendarCheck,
  Camera,
  Grid,
  Shield,
  FolderArchive,
  BarChart3,
  Cpu,
  Users,
  Settings,
  FileText,
  AlertTriangle
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { UserRole } from '../types';

interface NavItem {
  title: string;
  path: string;
  icon: React.ComponentType<{ className?: string }>;
  allowedRoles: UserRole[];
}

const navItems: NavItem[] = [
  { title: 'Overview', path: '/overview', icon: LayoutDashboard, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR', 'AUTHORIZED_STAFF'] },
  { title: 'Live Monitoring', path: '/monitoring', icon: Video, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR'] },
  { title: 'Examination Sessions', path: '/exams', icon: CalendarCheck, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR'] },
  { title: 'Cameras', path: '/cameras', icon: Camera, allowedRoles: ['ADMINISTRATOR'] },
  { title: 'Desk Configuration', path: '/roi', icon: Grid, allowedRoles: ['ADMINISTRATOR'] },
  { title: 'Alerts & Events', path: '/alerts', icon: AlertTriangle, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR', 'AUTHORIZED_STAFF'] },
  { title: 'Evidence Management', path: '/evidence', icon: FolderArchive, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR', 'AUTHORIZED_STAFF'] },
  { title: 'Reports & Analytics', path: '/reports', icon: BarChart3, allowedRoles: ['ADMINISTRATOR', 'INVIGILATOR', 'AUTHORIZED_STAFF'] },
  { title: 'System Performance', path: '/performance', icon: Cpu, allowedRoles: ['ADMINISTRATOR', 'AUTHORIZED_STAFF'] },
  { title: 'User Management', path: '/users', icon: Users, allowedRoles: ['ADMINISTRATOR'] },
  { title: 'Settings', path: '/settings', icon: Settings, allowedRoles: ['ADMINISTRATOR'] },
  { title: 'System Logs', path: '/logs', icon: FileText, allowedRoles: ['ADMINISTRATOR', 'AUTHORIZED_STAFF'] },
];

export const Sidebar: React.FC = () => {
  const { user } = useAuth();
  if (!user) return null;

  const filteredItems = navItems.filter((item) => item.allowedRoles.includes(user.role));

  return (
    <aside className="w-64 bg-sidebar text-sidebar-text flex flex-col shrink-0 min-h-screen border-r border-[#2D3944] select-none">
      {/* Institutional Branding */}
      <div className="h-16 flex items-center px-6 border-b border-[#2A3742] gap-3">
        <div className="w-8 h-8 rounded bg-primary flex items-center justify-center font-bold text-white text-sm tracking-wider border border-[#486378]">
          IVA
        </div>
        <div>
          <div className="text-sm font-semibold tracking-wide text-white">IVA-GUARD</div>
          <div className="text-[10px] uppercase tracking-wider text-text-muted">Exam Security Engine</div>
        </div>
      </div>

      {/* Role Pill Banner */}
      <div className="px-6 py-3 border-b border-[#2A3742] bg-[#1B232A]">
        <div className="text-[11px] text-text-muted uppercase tracking-wider mb-0.5">Signed In As</div>
        <div className="text-xs font-medium text-white truncate">{user.name}</div>
        <div className="inline-block mt-1 px-2 py-0.5 rounded text-[10px] font-semibold tracking-wider uppercase bg-[#263541] text-[#91B5CE] border border-[#344B5B]">
          {user.role.replace('_', ' ')}
        </div>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 py-4 px-3 space-y-1 overflow-y-auto">
        {filteredItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.path}
              to={item.path}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded text-xs font-medium transition-colors ${
                  isActive
                    ? 'bg-sidebar-active text-white border-l-2 border-[#5B88A5] pl-2.5'
                    : 'text-[#9FAEB8] hover:bg-sidebar-hover hover:text-white'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0 text-[#8297A6]" />
              <span className="truncate">{item.title}</span>
            </NavLink>
          );
        })}
      </nav>

      {/* System Edge Status Footer */}
      <div className="p-4 border-t border-[#2A3742] bg-[#1C252D] text-[11px] text-text-muted">
        <div className="flex items-center justify-between mb-1">
          <span>Engine Runtime</span>
          <span className="text-[#64B598] font-mono text-[10px]">CPU EDGE</span>
        </div>
        <div className="flex items-center justify-between">
          <span>Version</span>
          <span className="font-mono text-[10px] text-white">1.0.0</span>
        </div>
      </div>
    </aside>
  );
};
