import React from 'react';

interface StatusBadgeProps {
  status: string;
  size?: 'sm' | 'md';
}

export const StatusBadge: React.FC<StatusBadgeProps> = ({ status, size = 'md' }) => {
  const norm = status?.toUpperCase() || 'UNKNOWN';

  let bgClass = 'bg-[#EAEFF1] text-[#57676D] border-[#DCE1E3]';

  if (['NORMAL', 'CONNECTED', 'REVIEWED', 'OPERATIONAL', 'HEALTHY', 'COMPLETED'].includes(norm)) {
    bgClass = 'bg-status-success-bg text-status-success border-status-success/30';
  } else if (['ELEVATED', 'PENDING_REVIEW', 'READY', 'SCHEDULED', 'WARNING'].includes(norm)) {
    bgClass = 'bg-status-warning-bg text-status-warning border-status-warning/30';
  } else if (['ALERT', 'CRITICAL', 'ERROR', 'DISCONNECTED', 'INTERRUPTED'].includes(norm)) {
    bgClass = 'bg-status-critical-bg text-status-critical border-status-critical/30';
  } else if (norm === 'MONITORING') {
    bgClass = 'bg-[#E8F1F7] text-[#2C6288] border-[#A8C7DE]';
  }

  const paddingClass = size === 'sm' ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-xs';

  return (
    <span className={`inline-flex items-center font-semibold uppercase tracking-wider rounded border ${paddingClass} ${bgClass}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};
