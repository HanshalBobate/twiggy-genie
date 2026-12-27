"use client";

import { useState } from "react";
import {
  BookOpen,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Eye,
  Loader2,
  Receipt,
  Search,
  ShoppingCart,
  Truck,
  Wrench,
  XCircle,
} from "lucide-react";
import type { ToolTrace } from "@/lib/types";

const TOOL_ICONS: Record<string, typeof Wrench> = {
  search_restaurants: Search,
  get_menu: BookOpen,
  add_to_cart: ShoppingCart,
  view_cart: Eye,
  preview_order: Receipt,
  place_order: CheckCircle2,
  track_order: Truck,
  cancel_order: XCircle,
};

const FUN_RUNNING_COPY: Record<string, string> = {
  search_restaurants: "Genie is sniffing out the best kitchens nearby…",
  get_menu: "Genie is tasting the menu before you…",
  add_to_cart: "Tucking that dish safely into your cart…",
  view_cart: "Peeking inside your feast bag…",
  preview_order: "Counting rupees & double-checking guardrails…",
  place_order: "Waving the magic wand at the kitchen…",
  track_order: "Asking the genie lamp where your food is…",
  cancel_order: "Calling the kitchen to hold the pan…",
};

export function ToolTraceCard({ trace }: { trace: ToolTrace }) {
  const [expanded, setExpanded] = useState(false);
  const ToolIcon = TOOL_ICONS[trace.tool] || Wrench;
  const displaySummary =
    trace.status === "Running"
      ? FUN_RUNNING_COPY[trace.tool] || trace.summary
      : trace.summary;

  const badgeStyles =
    trace.status === "Error"
      ? "bg-red-500/15 border-red-500/30 text-red-300"
      : trace.status === "Running"
      ? "bg-orange-500/15 border-orange-400/35 text-orange-200"
      : "bg-emerald-500/12 border-emerald-400/30 text-emerald-200";

  return (
    <div
      className={`rounded-xl bg-night/80 border text-xs overflow-hidden transition-colors ${
        trace.status === "Error"
          ? "border-red-500/30"
          : trace.status === "Running"
          ? "border-orange-400/35"
          : "border-white/10 hover:border-emerald-400/25"
      }`}
    >
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="w-full px-3 py-2 flex items-center justify-between gap-2 hover:bg-white/[0.04] transition-colors text-left"
      >
        <div className="flex items-center gap-2 min-w-0">
          <span
            className={`h-6 w-6 rounded-lg border flex items-center justify-center shrink-0 ${badgeStyles}`}
          >
            {trace.status === "Running" ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : trace.status === "Error" ? (
              <XCircle className="h-3.5 w-3.5" />
            ) : (
              <ToolIcon className="h-3.5 w-3.5" />
            )}
          </span>
          <span
            className={`font-semibold capitalize shrink-0 ${
              trace.status === "Error"
                ? "text-red-300"
                : trace.status === "Running"
                ? "text-orange-300"
                : "text-emerald-200"
            }`}
          >
            {trace.tool.replace(/_/g, " ")}
          </span>
          <span className="text-zinc-400 truncate">{displaySummary}</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0">
          <span
            className={`px-1.5 py-0.5 rounded-full text-[10px] font-medium border ${badgeStyles}`}
          >
            {trace.status}
          </span>
          {expanded ? (
            <ChevronDown className="h-3.5 w-3.5 text-zinc-500" />
          ) : (
            <ChevronRight className="h-3.5 w-3.5 text-zinc-500" />
          )}
        </div>
      </button>

      {expanded && trace.result && (
        <pre className="px-3 py-2.5 border-t border-white/10 bg-black/25 text-[11px] text-zinc-300 font-mono overflow-x-auto max-h-52">
          {JSON.stringify(trace.result, null, 2)}
        </pre>
      )}
    </div>
  );
}
