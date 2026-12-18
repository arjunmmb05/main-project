import React from 'react';

interface RiskMeterProps {
  score: number; // 0.0 to 1.0
  elevatedThresh?: number;
  alertThresh?: number;
}

export const RiskMeter: React.FC<RiskMeterProps> = ({
  score,
  elevatedThresh = 0.45,
  alertThresh = 0.70,
}) => {
  const clamped = Math.max(0.0, Math.min(1.0, score));
  const percent = Math.round(clamped * 100);

  let barColor = 'bg-status-success';
  let textColor = 'text-status-success';
  let label = 'NORMAL';

  if (clamped >= alertThresh) {
    barColor = 'bg-status-critical';
    textColor = 'text-status-critical';
    label = 'ALERT';
  } else if (clamped >= elevatedThresh) {
    barColor = 'bg-status-warning';
    textColor = 'text-status-warning';
    label = 'ELEVATED';
  }

  return (
    <div className="w-full">
      <div className="flex items-center justify-between text-xs mb-1 font-mono">
        <span className="text-text-secondary text-[11px]">R_d = {clamped.toFixed(2)}</span>
        <span className={`text-[11px] font-semibold tracking-wider ${textColor}`}>{label}</span>
      </div>
      <div className="w-full h-2 bg-[#E2E7E9] rounded overflow-hidden flex">
        <div
          className={`h-full transition-all duration-300 ${barColor}`}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
};
