"use client";

export function DonutRing({
  percentage,
  label,
  sublabel,
  color = "#34d399",
  size = 104,
}: {
  percentage: number | null;
  label: string;
  sublabel?: string;
  color?: string;
  size?: number;
}) {
  const clamped = percentage === null ? 0 : Math.max(0, Math.min(100, percentage));
  const stroke = 9;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const offset = c - (clamped / 100) * c;

  return (
    <div className="flex items-center gap-4">
      <div className="relative shrink-0" style={{ width: size, height: size }}>
        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90" aria-hidden="true">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth={stroke}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke={color}
            strokeWidth={stroke}
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={offset}
            className="transition-all duration-700"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-lg font-bold text-white leading-none">
            {percentage === null ? "—" : `${Math.round(clamped)}%`}
          </span>
        </div>
      </div>
      <div className="min-w-0">
        <p className="text-sm font-semibold text-white">{label}</p>
        {sublabel && <p className="text-xs text-zinc-400 mt-0.5">{sublabel}</p>}
      </div>
    </div>
  );
}

export interface BarDatum {
  label: string;
  value: number;
  display?: string;
  colorClass?: string;
}

export function HorizontalBarList({
  items,
  emptyText = "No data available yet.",
}: {
  items: BarDatum[];
  emptyText?: string;
}) {
  if (!items.length || items.every((i) => i.value === 0)) {
    return <p className="text-xs text-zinc-500 py-4 text-center">{emptyText}</p>;
  }
  const max = Math.max(...items.map((i) => i.value), 1);

  return (
    <div className="space-y-3">
      {items.map((item) => {
        const widthPct = Math.max(item.value > 0 ? 4 : 0, (item.value / max) * 100);
        return (
          <div key={item.label} className="space-y-1">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="text-zinc-300 truncate">{item.label}</span>
              <span className="font-mono font-semibold text-white shrink-0">
                {item.display ?? item.value}
              </span>
            </div>
            <div className="h-2 rounded-full bg-white/8 overflow-hidden">
              <div
                className={`h-full rounded-full animate-bar-grow ${item.colorClass || "bg-gradient-to-r from-orange-500 to-amber-300"}`}
                style={{ width: `${widthPct}%` }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function RatioBar({
  leftLabel,
  leftValue,
  rightLabel,
  rightValue,
  leftColor = "bg-emerald-400",
  rightColor = "bg-zinc-600",
}: {
  leftLabel: string;
  leftValue: number;
  rightLabel: string;
  rightValue: number;
  leftColor?: string;
  rightColor?: string;
}) {
  const total = leftValue + rightValue;
  const leftPct = total > 0 ? Math.round((leftValue / total) * 100) : 0;
  const rightPct = total > 0 ? 100 - leftPct : 0;

  return (
    <div className="space-y-2">
      <div className="h-3 rounded-full bg-white/8 overflow-hidden flex">
        {total > 0 && (
          <>
            <div className={`${leftColor} transition-all duration-500`} style={{ width: `${leftPct}%` }} />
            <div className={`${rightColor} transition-all duration-500`} style={{ width: `${rightPct}%` }} />
          </>
        )}
      </div>
      <div className="flex items-center justify-between text-xs text-zinc-400">
        <span>
          <span className="font-semibold text-white">{leftValue}</span> {leftLabel} ({leftPct}%)
        </span>
        <span>
          <span className="font-semibold text-white">{rightValue}</span> {rightLabel} ({rightPct}%)
        </span>
      </div>
    </div>
  );
}
