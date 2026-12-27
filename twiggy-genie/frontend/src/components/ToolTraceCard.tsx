"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, ChevronRight, Loader2, XCircle } from "lucide-react";
import type { ToolTrace } from "@/lib/types";

export function ToolTraceCard({ trace }: { trace: ToolTrace }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-xl bg-night border border-white/10 text-xs overflow-hidden">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="w-full px-3 py-2 flex items-center justify-between gap-2 hover:bg-white/5 transition-colors text-left"
      >
        <div className="flex items-center gap-2 min-w-0">
          {trace.status === "Running" && <Loader2 className="h-3.5 w-3.5 text-orange-400 animate-spin shrink-0" />}
          {trace.status === "Success" && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />}
          {trace.status === "Error" && <XCircle className="h-3.5 w-3.5 text-red-400 shrink-0" />}
          <span
            className={`font-medium capitalize shrink-0 ${
              trace.status === "Error"
                ? "text-red-300"
                : trace.status === "Running"
                ? "text-orange-300"
                : "text-emerald-200"
            }`}
          >
            {trace.tool.replace(/_/g, " ")}
          </span>
          <span className="text-zinc-300 truncate">{trace.summary}</span>
        </div>
        <div className="flex items-center gap-1.5 shrink-0 text-zinc-500">
          <span>{trace.status}</span>
          {expanded ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
        </div>
      </button>

      {expanded && trace.result && (
        <pre className="px-3 py-2 border-t border-white/10 text-[11px] text-zinc-400 overflow-x-auto max-h-48">
          {JSON.stringify(trace.result, null, 2)}
        </pre>
      )}
    </div>
  );
}
