"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  Clock,
  Radio,
  RefreshCw,
  Search,
  ShieldAlert,
  Wrench,
} from "lucide-react";

import { EmptyTraceIllustration } from "@/components/FoodVisuals";
import { DonutRing, HorizontalBarList } from "@/components/MiniBarChart";
import { BrandLogo } from "@/components/BrandLogo";

interface Overview {
  total_requests: number;
  successful_requests: number;
  failed_requests: number;
  task_success_rate: number;
  avg_latency_ms: number | null;
  p50_latency_ms: number | null;
  p95_latency_ms: number | null;
  p99_latency_ms: number | null;
  avg_model_latency_ms: number | null;
  avg_mcp_latency_ms: number | null;
  avg_ttfe_ms: number | null;
  avg_ttft_ms: number | null;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  estimated_cost_usd: number | null;
  total_guardrail_blocks: number;
  total_tool_calls: number;
  total_tool_failures: number;
}

interface TraceSummary {
  id: string;
  session_id: string | null;
  user_ref: string;
  model: string;
  status: string;
  total_duration_ms: number;
  model_latency_ms: number;
  mcp_latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  tool_call_count: number;
  tool_failure_count: number;
  guardrail_block_count: number;
  created_at: string;
}

interface TraceEvent {
  id: number;
  trace_id: string;
  parent_event_id: number | null;
  event_type: string;
  tool_name: string | null;
  status: string;
  duration_ms: number | null;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

interface ToolMetric {
  tool_name: string;
  execution_count: number;
  success_count: number;
  failure_count: number;
  success_rate: number | null;
  avg_latency_ms: number | null;
  p95_latency_ms: number | null;
}

interface SafetyMetrics {
  allergen_blocks: number;
  dietary_blocks: number;
  budget_blocks: number;
  high_value_confirmations: number;
  invalid_confirmation_attempts: number;
  auth_failures: number;
  prompt_injection_blocks: number;
  total_guardrail_blocks: number;
}

interface LiveEvent {
  id: number;
  trace_id: string;
  event_type: string;
  tool_name: string | null;
  status: string;
  duration_ms: number | null;
  created_at: string;
}

function fmtMs(v: number | null): string {
  return v === null || v === undefined ? "—" : `${v.toFixed(0)} ms`;
}

export default function ObservabilityPage() {
  const router = useRouter();
  const [authError, setAuthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [hours, setHours] = useState<string>("");
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [traces, setTraces] = useState<TraceSummary[]>([]);
  const [tracesTotal, setTracesTotal] = useState(0);
  const [tools, setTools] = useState<ToolMetric[]>([]);
  const [safety, setSafety] = useState<SafetyMetrics | null>(null);
  const [selectedTrace, setSelectedTrace] = useState<TraceSummary | null>(null);
  const [selectedEvents, setSelectedEvents] = useState<TraceEvent[]>([]);
  const [expandedEvents, setExpandedEvents] = useState<Record<number, boolean>>({});
  const [liveConnected, setLiveConnected] = useState(false);
  const [liveEvents, setLiveEvents] = useState<LiveEvent[]>([]);
  const seenEventIds = useRef<Set<number>>(new Set());

  const loadAll = useCallback(async () => {
    setLoading(true);
    setAuthError(null);
    const hp = hours ? `?hours=${hours}` : "";
    const traceParams = new URLSearchParams({ limit: "25", offset: "0" });
    if (query.trim()) traceParams.set("q", query.trim());
    if (statusFilter) traceParams.set("status", statusFilter);

    try {
      const [ovR, trR, tlR, sfR] = await Promise.all([
        fetch(`/api/proxy/admin/observability/overview${hp}`),
        fetch(`/api/proxy/admin/observability/traces?${traceParams.toString()}`),
        fetch(`/api/proxy/admin/observability/tools${hp}`),
        fetch(`/api/proxy/admin/observability/safety${hp}`),
      ]);

      if (ovR.status === 401) {
        router.push("/login");
        return;
      }
      if (ovR.status === 403) {
        setAuthError("Administrator access required to view the AI Operations Console.");
        return;
      }
      if (ovR.ok) setOverview(await ovR.json());
      if (trR.ok) {
        const td = await trR.json();
        setTraces(td.items || []);
        setTracesTotal(td.total || 0);
      }
      if (tlR.ok) setTools(await tlR.json());
      if (sfR.ok) setSafety(await sfR.json());
    } finally {
      setLoading(false);
    }
  }, [hours, query, statusFilter, router]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (authError) return;
    const controller = new AbortController();
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    async function connectLive() {
      try {
        const res = await fetch("/api/proxy/admin/observability/live", {
          signal: controller.signal,
        });
        if (!res.ok || !res.body) {
          setLiveConnected(false);
          return;
        }
        setLiveConnected(true);
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const chunks = buffer.split("\n\n");
          buffer = chunks.pop() || "";
          for (const chunk of chunks) {
            const evLine = chunk.split("\n").find((l) => l.startsWith("event: "));
            const dataLine = chunk.split("\n").find((l) => l.startsWith("data: "));
            if (evLine?.slice(7).trim() === "trace_event" && dataLine) {
              try {
                const parsed = JSON.parse(dataLine.slice(6)) as LiveEvent;
                if (!seenEventIds.current.has(parsed.id)) {
                  seenEventIds.current.add(parsed.id);
                  setLiveEvents((prev) => [parsed, ...prev].slice(0, 20));
                }
              } catch {
                // ignore malformed chunk
              }
            }
          }
        }
      } catch {
        setLiveConnected(false);
      }
      if (!controller.signal.aborted) {
        reconnectTimer = setTimeout(connectLive, 5000);
      }
    }

    connectLive();
    return () => {
      controller.abort();
      if (reconnectTimer) clearTimeout(reconnectTimer);
    };
  }, [authError]);

  async function openTrace(trace: TraceSummary) {
    setSelectedTrace(trace);
    const res = await fetch(`/api/proxy/admin/observability/traces/${trace.id}`);
    if (res.ok) {
      const data = await res.json();
      setSelectedEvents(data.events || []);
    }
  }

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100 px-4 sm:px-6 py-6 max-w-7xl mx-auto space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/10">
        <div className="flex items-center gap-3">
          <Link
            href="/chat"
            className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white transition-colors"
            aria-label="Back to chat"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-white flex items-center gap-2">
              <Activity className="h-5 w-5 text-orange-400" />
              AI Operations Console
            </h1>
            <p className="text-xs text-zinc-400">Real-time execution traces, MCP analytics, and guardrails</p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/admin/operations"
            className="px-3 py-1.5 rounded-xl bg-surface border border-white/10 text-xs text-zinc-200 hover:border-orange-400/35 transition-colors"
          >
            Operations
          </Link>
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs border ${
              liveConnected
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : "bg-white/5 border-white/10 text-zinc-400"
            }`}
          >
            <Radio className={`h-3 w-3 ${liveConnected ? "animate-pulse" : ""}`} />
            {liveConnected ? "Live" : "Disconnected"}
          </span>
          <select
            value={hours}
            onChange={(e) => setHours(e.target.value)}
            aria-label="Time range"
            className="px-3 py-1.5 rounded-xl bg-surface border border-white/10 text-xs text-zinc-200"
          >
            <option value="">All time</option>
            <option value="1">Last 1h</option>
            <option value="24">Last 24h</option>
            <option value="168">Last 7d</option>
          </select>
          <button
            type="button"
            onClick={loadAll}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 min-h-[32px] sm:min-h-[30px] rounded-xl bg-orange-500 hover:bg-orange-600 text-xs font-semibold text-night transition-colors"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <div className="hidden xl:block pl-2 border-l border-white/10">
            <BrandLogo size="sm" />
          </div>
        </div>
      </header>

      {authError ? (
        <div className="p-8 rounded-2xl bg-surface border border-red-500/30 text-center space-y-2">
          <ShieldAlert className="h-8 w-8 text-red-400 mx-auto" />
          <p className="text-sm text-red-200">{authError}</p>
          <p className="text-xs text-zinc-400">
            Grant access using <code className="text-zinc-200">python scripts/promote_admin.py &lt;email&gt;</code>
          </p>
        </div>
      ) : (
        <>
          {/* Overview KPIs */}
          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3 animate-fade-up">
            {[
              { label: "Total Requests", value: overview ? String(overview.total_requests) : "—" },
              { label: "Success Rate", value: overview ? `${overview.task_success_rate}%` : "—" },
              { label: "Avg / p95 Latency", value: overview ? `${fmtMs(overview.avg_latency_ms)} / ${fmtMs(overview.p95_latency_ms)}` : "—" },
              { label: "Total Tokens", value: overview ? overview.total_tokens.toLocaleString() : "—" },
              { label: "Guardrail Blocks", value: overview ? String(overview.total_guardrail_blocks) : "—" },
            ].map((card) => (
              <div key={card.label} className="p-4 rounded-2xl card-elevated">
                <p className="text-xs text-zinc-400">{card.label}</p>
                <p className="text-lg font-bold text-white mt-1 truncate">{card.value}</p>
              </div>
            ))}
          </section>

          {/* Visual Performance & Latency Summary (real backend data only) */}
          <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-5 rounded-2xl card-elevated flex items-center justify-center md:justify-start">
              <DonutRing
                percentage={overview && overview.total_requests > 0 ? overview.task_success_rate : null}
                label="Task Success Rate"
                sublabel={
                  overview
                    ? `${overview.successful_requests} ok · ${overview.failed_requests} failed`
                    : "Waiting for requests"
                }
              />
            </div>

            <div className="p-5 rounded-2xl card-elevated space-y-2.5">
              <h2 className="text-sm font-semibold text-white">Latency Percentiles</h2>
              <HorizontalBarList
                emptyText="No latency samples recorded yet."
                items={
                  overview && overview.avg_latency_ms !== null
                    ? [
                        { label: "Avg", value: overview.avg_latency_ms || 0, display: fmtMs(overview.avg_latency_ms) },
                        { label: "p50", value: overview.p50_latency_ms || 0, display: fmtMs(overview.p50_latency_ms), colorClass: "bg-gradient-to-r from-emerald-500 to-emerald-300" },
                        { label: "p95", value: overview.p95_latency_ms || 0, display: fmtMs(overview.p95_latency_ms), colorClass: "bg-gradient-to-r from-amber-500 to-orange-300" },
                        { label: "p99", value: overview.p99_latency_ms || 0, display: fmtMs(overview.p99_latency_ms), colorClass: "bg-gradient-to-r from-purple-500 to-pink-400" },
                      ]
                    : []
                }
              />
            </div>

            <div className="p-5 rounded-2xl card-elevated space-y-2.5">
              <h2 className="text-sm font-semibold text-white">Model vs MCP Latency</h2>
              <HorizontalBarList
                emptyText="No model/MCP breakdown yet."
                items={
                  overview && (overview.avg_model_latency_ms !== null || overview.avg_mcp_latency_ms !== null)
                    ? [
                        { label: "LLM Inference (avg)", value: overview.avg_model_latency_ms || 0, display: fmtMs(overview.avg_model_latency_ms), colorClass: "bg-gradient-to-r from-purple-500 to-violet-300" },
                        { label: "MCP Tools (avg)", value: overview.avg_mcp_latency_ms || 0, display: fmtMs(overview.avg_mcp_latency_ms), colorClass: "bg-gradient-to-r from-orange-500 to-amber-300" },
                      ]
                    : []
                }
              />
            </div>
          </section>

          {/* Tool + Safety Analytics */}
          <section className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <div className="lg:col-span-2 p-5 rounded-2xl card-elevated space-y-4 overflow-x-auto">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <Wrench className="h-4 w-4 text-orange-400" />
                MCP Tool Analytics
              </h2>
              <HorizontalBarList
                emptyText="No tool executions recorded yet."
                items={tools.map((t) => ({
                  label: t.tool_name,
                  value: t.execution_count,
                  display: `${t.execution_count} call${t.execution_count === 1 ? "" : "s"}`,
                }))}
              />
              <table className="w-full text-xs text-left min-w-[460px]">
                <thead className="text-zinc-400 border-b border-white/10">
                  <tr>
                    <th className="py-2 pr-3">Tool</th>
                    <th className="py-2 px-2">Calls</th>
                    <th className="py-2 px-2">Success</th>
                    <th className="py-2 px-2">Failures</th>
                    <th className="py-2 pl-2 text-right">Avg Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {tools.map((t) => (
                    <tr key={t.tool_name} className="hover:bg-white/[0.02]">
                      <td className="py-2 pr-3 font-mono text-orange-300">{t.tool_name}</td>
                      <td className="py-2 px-2 text-zinc-200">{t.execution_count}</td>
                      <td className="py-2 px-2 text-emerald-300">
                        {t.success_rate !== null ? `${t.success_rate}%` : "—"}
                      </td>
                      <td className="py-2 px-2 text-red-300">{t.failure_count}</td>
                      <td className="py-2 pl-2 text-right text-zinc-300">{fmtMs(t.avg_latency_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="p-5 rounded-2xl card-elevated space-y-3 text-xs">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <ShieldAlert className="h-4 w-4 text-orange-400" />
                Safety Analytics
              </h2>
              {safety ? (
                <>
                  <HorizontalBarList
                    emptyText="Zero safety interventions recorded."
                    items={[
                      { label: "Allergen blocks", value: safety.allergen_blocks, colorClass: "bg-gradient-to-r from-red-500 to-rose-400" },
                      { label: "Dietary blocks", value: safety.dietary_blocks, colorClass: "bg-gradient-to-r from-emerald-500 to-emerald-300" },
                      { label: "Budget blocks", value: safety.budget_blocks, colorClass: "bg-gradient-to-r from-amber-500 to-yellow-300" },
                      { label: "High-value confirmations", value: safety.high_value_confirmations, colorClass: "bg-gradient-to-r from-orange-500 to-amber-300" },
                      { label: "Invalid confirmations", value: safety.invalid_confirmation_attempts, colorClass: "bg-gradient-to-r from-pink-500 to-rose-300" },
                      { label: "Auth failures", value: safety.auth_failures, colorClass: "bg-gradient-to-r from-purple-500 to-violet-300" },
                      { label: "Prompt-injection blocks", value: safety.prompt_injection_blocks, colorClass: "bg-gradient-to-r from-red-600 to-orange-400" },
                    ]}
                  />
                  <div className="pt-2 border-t border-white/10 space-y-1">
                    {[
                      ["Allergen blocks", safety.allergen_blocks],
                      ["Dietary blocks", safety.dietary_blocks],
                      ["Budget blocks", safety.budget_blocks],
                      ["High-value confirmations", safety.high_value_confirmations],
                      ["Invalid confirmations", safety.invalid_confirmation_attempts],
                      ["Auth failures", safety.auth_failures],
                      ["Prompt-injection blocks", safety.prompt_injection_blocks],
                    ].map(([label, val]) => (
                      <div key={String(label)} className="flex justify-between py-0.5">
                        <span className="text-zinc-400">{label}</span>
                        <span className="font-mono font-semibold text-white">{val}</span>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <p className="text-zinc-500">No safety data yet.</p>
              )}
            </div>
          </section>

          {/* Execution Traces + Detail Timeline */}
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="p-5 rounded-2xl card-elevated space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-sm font-semibold text-white">
                  Execution Traces ({tracesTotal})
                </h2>
                <div className="flex items-center gap-2">
                  <div className="relative">
                    <Search className="h-3.5 w-3.5 text-zinc-500 absolute left-2.5 top-2" />
                    <input
                      type="text"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="Search trace/session"
                      className="pl-8 pr-2.5 py-1.5 rounded-lg bg-night border border-white/10 text-xs text-white w-52 sm:w-56"
                    />
                  </div>
                  <select
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                    aria-label="Filter by status"
                    className="px-2 py-1.5 rounded-lg bg-night border border-white/10 text-xs text-zinc-200"
                  >
                    <option value="">All</option>
                    <option value="success">Success</option>
                    <option value="error">Error</option>
                    <option value="running">Running</option>
                  </select>
                </div>
              </div>

              {traces.length === 0 ? (
                <div className="py-8 flex flex-col items-center gap-2 text-center">
                  <EmptyTraceIllustration className="h-16 w-16 opacity-85" />
                  <p className="text-xs text-zinc-500">No traces recorded yet.</p>
                </div>
              ) : (
                <div className="space-y-2 max-h-[420px] overflow-y-auto">
                  {traces.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => openTrace(t)}
                      className={`w-full text-left p-3 rounded-xl border text-xs transition-colors ${
                        selectedTrace?.id === t.id
                          ? "bg-orange-500/10 border-orange-500/40"
                          : "bg-night border-white/10 hover:bg-white/5"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-zinc-200 truncate">{t.id.slice(0, 12)}…</span>
                        <span
                          className={`px-2 py-0.5 rounded-full text-[10px] uppercase ${
                            t.status === "success"
                              ? "bg-emerald-500/15 text-emerald-300"
                              : t.status === "error"
                              ? "bg-red-500/15 text-red-300"
                              : "bg-orange-500/15 text-orange-300"
                          }`}
                        >
                          {t.status}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-3 text-[11px] text-zinc-400 mt-1.5">
                        <span>{t.model}</span>
                        <span>{t.total_duration_ms} ms</span>
                        <span>{t.tool_call_count} tools</span>
                        <span>{new Date(t.created_at).toLocaleTimeString()}</span>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <div className="p-5 rounded-2xl bg-surface border border-white/10 space-y-3">
              <h2 className="text-sm font-semibold text-white">Trace Timeline</h2>
              {!selectedTrace ? (
                <p className="text-xs text-zinc-500 py-8 text-center">
                  Select a trace to inspect its execution timeline.
                </p>
              ) : (
                <div className="space-y-2 max-h-[420px] overflow-y-auto">
                  {selectedEvents.map((ev) => {
                    const isOpen = !!expandedEvents[ev.id];
                    return (
                      <div key={ev.id} className="rounded-xl bg-night border border-white/10 text-xs">
                        <button
                          type="button"
                          onClick={() =>
                            setExpandedEvents((prev) => ({ ...prev, [ev.id]: !prev[ev.id] }))
                          }
                          className="w-full px-3 py-2 flex items-center justify-between gap-2 text-left"
                        >
                          <div className="min-w-0">
                            <span className="font-mono text-orange-300">{ev.event_type}</span>
                            {ev.tool_name && (
                              <span className="ml-2 text-zinc-300">({ev.tool_name})</span>
                            )}
                          </div>
                          <div className="flex items-center gap-2 text-[11px] text-zinc-400 shrink-0">
                            {ev.duration_ms !== null && (
                              <span className="inline-flex items-center gap-1">
                                <Clock className="h-3 w-3" />
                                {ev.duration_ms}ms
                              </span>
                            )}
                            {isOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                          </div>
                        </button>
                        {isOpen && (
                          <pre className="px-3 py-2 border-t border-white/10 text-[11px] text-zinc-400 overflow-x-auto">
                            {JSON.stringify(ev.metadata_json, null, 2)}
                          </pre>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </section>

          {/* Live Event Feed */}
          <section className="p-5 rounded-2xl bg-surface border border-white/10 space-y-2">
            <h2 className="text-sm font-semibold text-white">Live Event Stream</h2>
            {liveEvents.length === 0 ? (
              <p className="text-xs text-zinc-500">Waiting for new AI trace events...</p>
            ) : (
              <div className="space-y-1 max-h-48 overflow-y-auto text-xs font-mono">
                {liveEvents.map((ev) => (
                  <div key={ev.id} className="flex flex-wrap justify-between gap-2 px-2 py-1 rounded bg-night">
                    <span className="text-orange-300">
                      {ev.event_type} {ev.tool_name ? `(${ev.tool_name})` : ""}
                    </span>
                    <span className="text-zinc-500">
                      {ev.status} · {ev.trace_id.slice(0, 8)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
