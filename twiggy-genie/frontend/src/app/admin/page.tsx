"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  Cpu,
  Lock,
  LogOut,
  RefreshCw,
  ShieldAlert,
  ShoppingBag,
  Sparkles,
  TrendingDown,
  Zap,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

// Intentionally simple frontend-only demo gate (insecure by design per request).
const DEMO_USER = "admin";
const DEMO_PASS = "genie";
const SESSION_KEY = "tg_demo_admin_unlocked";

interface DemoStats {
  orders: {
    total: number;
    total_revenue_paise: number;
    by_status: Record<string, number>;
  };
  ai: {
    total_turns: number;
    error_turns: number;
    groq_api_calls: number;
    fast_path_hits: number;
    estimated_api_calls_saved: number;
    baseline_calls_without_fast_path: number;
    savings_pct: number;
    groq_failovers: number;
    tool_use_recovered: number;
    search_caps_triggered: number;
    guardrail_blocks: number;
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  recent_traces: Array<{
    id_short: string;
    created_at: string | null;
    status: string;
    route: "fast_path" | "groq_llm";
    tool_calls: number;
    total_tokens: number;
    latency_ms: number;
    guardrail_blocks: number;
  }>;
}

export default function AdminDemoPage() {
  const [unlocked, setUnlocked] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loginError, setLoginError] = useState<string | null>(null);
  const [stats, setStats] = useState<DemoStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);

  useEffect(() => {
    try {
      if (sessionStorage.getItem(SESSION_KEY) === "1") {
        setUnlocked(true);
      }
    } catch {
      // ignore storage failure
    }
    setHydrated(true);
  }, []);

  const loadStats = useCallback(async () => {
    setLoading(true);
    setFetchError(null);
    try {
      const res = await fetch("/api/proxy/stats/demo", { cache: "no-store" });
      if (!res.ok) {
        setFetchError("Could not load aggregate statistics from backend.");
        return;
      }
      setStats(await res.json());
    } catch {
      setFetchError("Network error while fetching stats.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (unlocked) {
      loadStats();
    }
  }, [unlocked, loadStats]);

  function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    if (username.trim() === DEMO_USER && password === DEMO_PASS) {
      setUnlocked(true);
      setLoginError(null);
      try {
        sessionStorage.setItem(SESSION_KEY, "1");
      } catch {
        // ignore
      }
    } else {
      setLoginError("Invalid username or password. (Demo hint: admin / genie)");
    }
  }

  function handleLock() {
    setUnlocked(false);
    setUsername("");
    setPassword("");
    try {
      sessionStorage.removeItem(SESSION_KEY);
    } catch {
      // ignore
    }
  }

  if (!hydrated) {
    return <div className="min-h-dvh bg-genie-ambient" />;
  }

  if (!unlocked) {
    return (
      <div className="min-h-dvh bg-genie-ambient text-zinc-100 flex items-center justify-center p-4">
        <div className="w-full max-w-md rounded-3xl card-elevated p-7 sm:p-8 space-y-6 border border-orange-400/20">
          <div className="space-y-2">
            <Link href="/" className="inline-block">
              <BrandLogo size="md" showTagline />
            </Link>
            <h1 className="text-2xl font-bold text-white pt-2">Admin Stats Gate</h1>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Lightweight frontend-only demo gate (intentionally insecure, non-PII aggregate stats only).
            </p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1.5" htmlFor="admin-user">
                Username
              </label>
              <input
                id="admin-user"
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="admin"
                autoComplete="off"
                className="w-full px-3.5 py-2.5 rounded-xl bg-night/80 border border-white/10 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-400"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-zinc-300 mb-1.5" htmlFor="admin-pass">
                Password
              </label>
              <input
                id="admin-pass"
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="genie"
                autoComplete="off"
                className="w-full px-3.5 py-2.5 rounded-xl bg-night/80 border border-white/10 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-400"
              />
            </div>

            {loginError && (
              <p role="alert" className="text-xs text-red-300 bg-red-500/10 border border-red-500/30 rounded-lg px-3 py-2">
                {loginError}
              </p>
            )}

            <button
              type="submit"
              className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night font-semibold text-sm transition-colors shadow-[0_8px_20px_-8px_rgba(255,178,36,0.55)]"
            >
              <Lock className="h-4 w-4" />
              Enter Admin Dashboard
            </button>
          </form>

          <p className="text-[11px] text-zinc-500 text-center">
            Demo credentials: <code className="text-orange-300">admin</code> /{" "}
            <code className="text-orange-300">genie</code>
          </p>
        </div>
      </div>
    );
  }

  const ai = stats?.ai;
  const orders = stats?.orders;
  const baseline = ai?.baseline_calls_without_fast_path || 0;
  const savedPct = ai?.savings_pct || 0;
  const llmPct = baseline > 0 ? Math.max(0, 100 - savedPct) : 0;

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link href="/" className="shrink-0">
              <BrandLogo size="sm" />
            </Link>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 border border-amber-400/35 text-amber-200 uppercase tracking-wider shrink-0">
              Demo Admin
            </span>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <Link
              href="/admin/observability"
              className="hidden sm:inline-flex px-3 py-1.5 rounded-lg bg-surface border border-white/10 text-zinc-300 hover:text-white transition-colors"
            >
              Full Observability
            </Link>
            <button
              type="button"
              onClick={loadStats}
              disabled={loading}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-surface border border-white/10 text-zinc-200 hover:border-orange-400/40 transition-colors"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={handleLock}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-red-500/12 border border-red-500/30 text-red-300 hover:bg-red-500/20 transition-colors"
            >
              <LogOut className="h-3.5 w-3.5" />
              Lock
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6 animate-fade-up">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-white">
              Orders &amp; Fast-Path Efficiency
            </h1>
            <p className="text-sm text-zinc-400 mt-1">
              Live aggregate metrics comparing traditional Groq LLM calls vs deterministic Fast-Path + Local SQLite RAG.
            </p>
          </div>
          <span className="text-[11px] text-zinc-500">
            Frontend-only demo gate · Non-PII aggregates only
          </span>
        </div>

        {fetchError && (
          <div role="alert" className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 text-sm text-red-300">
            {fetchError}
          </div>
        )}

        {/* Primary KPI Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-2xl card-elevated p-5 space-y-2">
            <div className="flex items-center justify-between text-xs text-zinc-400">
              <span>Orders Placed</span>
              <ShoppingBag className="h-4 w-4 text-orange-400" />
            </div>
            <p className="text-3xl font-bold text-white font-mono">
              {orders?.total ?? "—"}
            </p>
            <p className="text-xs text-zinc-400">
              GMV ₹{((orders?.total_revenue_paise || 0) / 100).toLocaleString("en-IN", { maximumFractionDigits: 0 })}
            </p>
          </div>

          <div className="rounded-2xl card-elevated p-5 space-y-2">
            <div className="flex items-center justify-between text-xs text-zinc-400">
              <span>Groq API Calls Done</span>
              <Cpu className="h-4 w-4 text-amber-300" />
            </div>
            <p className="text-3xl font-bold text-white font-mono">
              {ai?.groq_api_calls ?? "—"}
            </p>
            <p className="text-xs text-zinc-400">
              Across {ai?.total_turns ?? 0} total AI turns
            </p>
          </div>

          <div className="rounded-2xl card-elevated p-5 space-y-2 border border-emerald-400/25">
            <div className="flex items-center justify-between text-xs text-emerald-300">
              <span>API Calls Saved</span>
              <Zap className="h-4 w-4 text-emerald-400" />
            </div>
            <p className="text-3xl font-bold text-emerald-300 font-mono">
              {ai?.estimated_api_calls_saved ?? "—"}
            </p>
            <p className="text-xs text-zinc-400">
              {ai?.fast_path_hits ?? 0} Fast-Path / Local RAG hits (×2 calls est.)
            </p>
          </div>

          <div className="rounded-2xl card-elevated p-5 space-y-2 border border-orange-400/25">
            <div className="flex items-center justify-between text-xs text-orange-200">
              <span>LLM Call Reduction</span>
              <TrendingDown className="h-4 w-4 text-orange-400" />
            </div>
            <p className="text-3xl font-bold text-orange-300 font-mono">
              {ai ? `${ai.savings_pct}%` : "—"}
            </p>
            <p className="text-xs text-zinc-400">
              Baseline without Fast-Path: {baseline} calls
            </p>
          </div>
        </div>

        {/* Visual Split Bar: Fast-Path vs Groq LLM */}
        <div className="rounded-2xl card-elevated p-5 sm:p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="font-semibold text-white flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-orange-400" />
                Deterministic Fast-Path vs Traditional LLM Calls
              </h2>
              <p className="text-xs text-zinc-400 mt-0.5">
                Each Fast-Path + Local SQLite RAG hit replaces ~2 Groq calls (tool selection + reply synthesis).
              </p>
            </div>
            <span className="text-xs font-mono text-zinc-300">
              {ai?.estimated_api_calls_saved ?? 0} saved / {baseline} baseline
            </span>
          </div>

          <div className="h-5 w-full rounded-full bg-night/80 border border-white/10 overflow-hidden flex">
            {baseline > 0 ? (
              <>
                <div
                  className="h-full bg-gradient-to-r from-emerald-500 to-emerald-400 animate-bar-grow"
                  style={{ width: `${savedPct}%` }}
                  title={`Saved by Fast-Path: ${savedPct}%`}
                />
                <div
                  className="h-full bg-gradient-to-r from-orange-500 to-amber-400 animate-bar-grow"
                  style={{ width: `${llmPct}%` }}
                  title={`Live Groq LLM calls: ${llmPct.toFixed(1)}%`}
                />
              </>
            ) : (
              <div className="h-full w-full flex items-center justify-center text-[10px] text-zinc-500">
                No AI traces recorded yet
              </div>
            )}
          </div>

          <div className="flex flex-wrap gap-5 text-xs">
            <span className="inline-flex items-center gap-2 text-emerald-200">
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
              Saved by Fast-Path &amp; Local RAG ({savedPct}%)
            </span>
            <span className="inline-flex items-center gap-2 text-orange-200">
              <span className="h-2.5 w-2.5 rounded-full bg-orange-400" />
              Live Groq API calls ({llmPct.toFixed(1)}%)
            </span>
          </div>
        </div>

        {/* Orders by Status + Reliability Row */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div className="rounded-2xl card-elevated p-5 space-y-4">
            <h2 className="font-semibold text-white flex items-center gap-2">
              <ShoppingBag className="h-4 w-4 text-orange-400" />
              Orders by Status
            </h2>
            {orders && Object.keys(orders.by_status).length > 0 ? (
              <div className="space-y-3">
                {Object.entries(orders.by_status)
                  .sort((a, b) => b[1] - a[1])
                  .map(([st, cnt]) => {
                    const pct = orders.total > 0 ? (cnt / orders.total) * 100 : 0;
                    return (
                      <div key={st} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <span className="text-zinc-200 font-medium">{st.replace(/_/g, " ")}</span>
                          <span className="font-mono text-orange-300">{cnt}</span>
                        </div>
                        <div className="h-2 rounded-full bg-night/80 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-gradient-to-r from-orange-500 to-amber-300 animate-bar-grow"
                            style={{ width: `${Math.max(4, pct)}%` }}
                          />
                        </div>
                      </div>
                    );
                  })}
              </div>
            ) : (
              <p className="text-xs text-zinc-500 py-4">No orders placed in this database yet.</p>
            )}
          </div>

          <div className="rounded-2xl card-elevated p-5 space-y-4">
            <h2 className="font-semibold text-white flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-emerald-400" />
              Resilience &amp; Safety Totals
            </h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              {[
                { label: "Total Tokens Used", value: (ai?.total_tokens || 0).toLocaleString("en-IN") },
                { label: "Guardrail Blocks", value: ai?.guardrail_blocks ?? 0 },
                { label: "Groq Key Failovers", value: ai?.groq_failovers ?? 0 },
                { label: "Tool-Call Recoveries", value: ai?.tool_use_recovered ?? 0 },
                { label: "Search Caps Hit", value: ai?.search_caps_triggered ?? 0 },
                { label: "Error Turns", value: ai?.error_turns ?? 0 },
              ].map((item) => (
                <div key={item.label} className="p-3.5 rounded-xl bg-night/60 border border-white/10">
                  <p className="text-zinc-400">{item.label}</p>
                  <p className="text-xl font-bold text-white font-mono mt-1">{item.value}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Recent Anonymized Traces */}
        <div className="rounded-2xl card-elevated overflow-hidden">
          <div className="px-5 py-4 border-b border-white/10 flex items-center justify-between">
            <h2 className="font-semibold text-white flex items-center gap-2">
              <Activity className="h-4 w-4 text-orange-400" />
              Recent AI Turns (Anonymized)
            </h2>
            <span className="text-[11px] text-zinc-500">Latest 12</span>
          </div>
          {stats && stats.recent_traces.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-night/60 text-zinc-400 border-b border-white/10">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Trace</th>
                    <th className="px-4 py-2.5 font-medium">Route</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="px-4 py-2.5 font-medium">Tools</th>
                    <th className="px-4 py-2.5 font-medium">Tokens</th>
                    <th className="px-4 py-2.5 font-medium">Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {stats.recent_traces.map((t) => (
                    <tr key={t.id_short} className="border-b border-white/5 last:border-b-0">
                      <td className="px-4 py-2.5 font-mono text-zinc-300">{t.id_short}</td>
                      <td className="px-4 py-2.5">
                        {t.route === "fast_path" ? (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-500/15 border border-emerald-400/35 text-emerald-200">
                            FAST-PATH (0 tokens)
                          </span>
                        ) : (
                          <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-orange-500/15 border border-orange-400/35 text-orange-200">
                            GROQ LLM
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`capitalize ${
                            t.status === "error" ? "text-red-300" : "text-emerald-300"
                          }`}
                        >
                          {t.status}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300">{t.tool_calls}</td>
                      <td className="px-4 py-2.5 font-mono text-zinc-300">{t.total_tokens}</td>
                      <td className="px-4 py-2.5 font-mono text-zinc-400">{t.latency_ms} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="px-5 py-6 text-xs text-zinc-500">
              No AI turns logged yet. Start chatting with Genie to populate live stats.
            </p>
          )}
        </div>
      </main>
    </div>
  );
}
