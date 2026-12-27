"use client";

import { Check, ChefHat, ClipboardCheck, Home, PackageCheck, Truck, XCircle } from "lucide-react";

const LIFECYCLE_STEPS = [
  { key: "PLACED", label: "Placed", icon: ClipboardCheck },
  { key: "ACCEPTED", label: "Accepted", icon: Check },
  { key: "PREPARING", label: "Preparing", icon: ChefHat },
  { key: "READY_FOR_PICKUP", label: "Ready", icon: PackageCheck },
  { key: "OUT_FOR_DELIVERY", label: "On the way", icon: Truck },
  { key: "DELIVERED", label: "Delivered", icon: Home },
] as const;

export function OrderLifecycleStepper({ status }: { status: string }) {
  const upper = status.toUpperCase();
  const isTerminalError = upper === "CANCELLED" || upper === "REJECTED" || upper === "DELIVERY_FAILED";

  if (isTerminalError) {
    return (
      <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/25 flex items-center gap-3">
        <span className="h-9 w-9 rounded-full bg-red-500/20 border border-red-500/35 flex items-center justify-center text-red-300 shrink-0">
          <XCircle className="h-5 w-5" />
        </span>
        <div>
          <p className="text-sm font-semibold text-red-200">Order {upper.replace(/_/g, " ")}</p>
          <p className="text-xs text-red-300/80">
            This order has reached a terminal state and will not progress further.
          </p>
        </div>
      </div>
    );
  }

  const activeIndex = LIFECYCLE_STEPS.findIndex((s) => s.key === upper);
  const resolvedIndex = activeIndex >= 0 ? activeIndex : 0;
  const pct = Math.round(((resolvedIndex + 0.5) / LIFECYCLE_STEPS.length) * 100);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between text-xs text-zinc-400">
        <span>Lifecycle progress</span>
        <span className="text-orange-300 font-medium">
          Step {resolvedIndex + 1} of {LIFECYCLE_STEPS.length}
        </span>
      </div>

      {/* Desktop horizontal stepper */}
      <div className="hidden sm:block relative pt-1">
        <div className="absolute left-[8.33%] right-[8.33%] top-6 h-1 rounded-full bg-white/10" aria-hidden="true" />
        <div
          className="absolute left-[8.33%] top-6 h-1 rounded-full bg-gradient-to-r from-orange-500 to-emerald-400 transition-all duration-500"
          style={{ width: `${(resolvedIndex / (LIFECYCLE_STEPS.length - 1)) * 83.34}%` }}
          aria-hidden="true"
        />
        <ol className="relative grid grid-cols-6 gap-2">
          {LIFECYCLE_STEPS.map((step, i) => {
            const Icon = step.icon;
            const done = i < resolvedIndex;
            const current = i === resolvedIndex;
            return (
              <li key={step.key} className="flex flex-col items-center text-center gap-2">
                <span
                  className={`h-10 w-10 rounded-full flex items-center justify-center border transition-all ${
                    done
                      ? "bg-emerald-500/20 border-emerald-400/60 text-emerald-300"
                      : current
                      ? "bg-orange-500 text-night border-orange-300 shadow-[0_0_20px_-4px_rgba(255,178,36,0.75)]"
                      : "bg-night border-white/15 text-zinc-500"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                </span>
                <span
                  className={`text-[11px] font-medium leading-tight ${
                    current ? "text-orange-300" : done ? "text-emerald-200" : "text-zinc-500"
                  }`}
                >
                  {step.label}
                </span>
              </li>
            );
          })}
        </ol>
      </div>

      {/* Mobile compact progress bar + stage pills */}
      <div className="sm:hidden space-y-2.5">
        <div className="h-2 rounded-full bg-white/10 overflow-hidden">
          <div
            className="h-full rounded-full bg-gradient-to-r from-orange-500 to-emerald-400 transition-all duration-500"
            style={{ width: `${pct}%` }}
          />
        </div>
        <div className="flex flex-wrap gap-1.5">
          {LIFECYCLE_STEPS.map((step, i) => {
            const done = i < resolvedIndex;
            const current = i === resolvedIndex;
            return (
              <span
                key={step.key}
                className={`px-2 py-0.5 rounded-full text-[11px] border ${
                  current
                    ? "bg-orange-500/20 border-orange-400/50 text-orange-200 font-medium"
                    : done
                    ? "bg-emerald-500/10 border-emerald-400/30 text-emerald-300"
                    : "bg-white/5 border-white/10 text-zinc-500"
                }`}
              >
                {step.label}
              </span>
            );
          })}
        </div>
      </div>
    </div>
  );
}
