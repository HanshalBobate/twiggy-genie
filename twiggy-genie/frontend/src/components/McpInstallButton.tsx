"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Check, Copy, Download, Lock } from "lucide-react";

const FALLBACK_TOOLS = [
  {
    name: "search_restaurants",
    description:
      "Search open restaurants filtered by city, cuisine, query, rating, price band, ETA, and vegetarian availability.",
    inputs: ["city?", "cuisine?", "query?", "veg_only?", "min_rating?", "max_eta_minutes?", "limit?"],
  },
  {
    name: "get_menu",
    description:
      "Fetch full structured menu for a restaurant including veg_type, jain_friendly, spice_level, allergens, and price_paise.",
    inputs: ["restaurant_id"],
  },
  {
    name: "add_to_cart",
    description:
      "Add a dish to the authenticated user's cart. Server enforces open hours, single-restaurant cart, diet, allergens (fail-closed), and budget.",
    inputs: ["dish_id", "quantity?"],
  },
  {
    name: "view_cart",
    description:
      "Return the authenticated user's current cart items and server-calculated subtotal_paise.",
    inputs: [],
  },
  {
    name: "preview_order",
    description:
      "Re-validate all guardrails, compute ₹40 delivery fee & simulated ETA, and issue a single-use 5-minute confirmation_id.",
    inputs: ["user_lat?", "user_lng?"],
  },
  {
    name: "place_order",
    description:
      "Atomically create an order using a valid confirmation_id from preview_order. Requires confirm_high_value=true above ₹2,000.",
    inputs: ["confirmation_id", "delivery_address?", "confirm_high_value?", "idempotency_key?"],
  },
  {
    name: "track_order",
    description:
      "Retrieve the simulated lifecycle status (PLACED → DELIVERED), ETA, and timestamped status history for an owned order.",
    inputs: ["order_id"],
  },
  {
    name: "cancel_order",
    description:
      "Cancel an eligible owned order (before dispatch/delivery) and release simulated inventory reservations.",
    inputs: ["order_id", "reason?"],
  },
];

function resolveMcpUrl(): string {
  // Always derive dynamically from the live deployment origin (works on localhost,
  // Docker, Cloudflare Tunnel, Render, or any custom domain).
  if (typeof window !== "undefined" && window.location?.origin) {
    return `${window.location.origin.replace(/\/+$/, "")}/mcp`;
  }
  const envUrl = (process.env.NEXT_PUBLIC_MCP_URL || "").trim().replace(/\/+$/, "");
  if (envUrl) return envUrl.endsWith("/mcp") ? envUrl : `${envUrl}/mcp`;
  return "/mcp";
}

export function McpInstallButton() {
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState(false);
  const [loggedIn, setLoggedIn] = useState(false);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/proxy/auth/me", { cache: "no-store" })
      .then((res) => {
        if (active) {
          setLoggedIn(res.ok);
          setChecked(true);
        }
      })
      .catch(() => {
        if (active) {
          setLoggedIn(false);
          setChecked(true);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleDownloadConfig() {
    if (!loggedIn || busy) return;
    setBusy(true);
    setError(null);
    try {
      const mcpUrl = resolveMcpUrl();
      const res = await fetch("/api/proxy/auth/mcp-token", { method: "POST" });
      if (res.status === 401) {
        setLoggedIn(false);
        setError("Please log in first to generate your persisted MCP config.");
        return;
      }
      if (!res.ok) {
        setError("Could not generate MCP credentials. Try again.");
        return;
      }
      const data = await res.json();
      const token: string = data.token;
      const tools = Array.isArray(data.tools) && data.tools.length ? data.tools : FALLBACK_TOOLS;

      const config = {
        mcpServers: {
          "twiggy-genie": {
            url: mcpUrl,
            transport: "streamable-http",
            headers: {
              Authorization: `Bearer ${token}`,
            },
          },
        },
        authentication: {
          required: true,
          scheme: "Bearer",
          persisted_ttl_days: data.expires_in_days ?? 30,
          user_email: data.user_email ?? null,
          note: "This token is persisted in the Twiggy Genie database and bound to your account. Keep this file private.",
        },
        tools,
        compatibility: [
          "Claude Desktop",
          "Cursor",
          "Windsurf",
          "VS Code MCP",
          "MCP Inspector",
        ],
      };

      const blob = new Blob([JSON.stringify(config, null, 2)], {
        type: "application/json;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "twiggy-genie-mcp.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setError("Network error while creating MCP config.");
    } finally {
      setBusy(false);
    }
  }

  async function handleCopyUrl() {
    if (!loggedIn) return;
    try {
      await navigator.clipboard.writeText(resolveMcpUrl());
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy URL to clipboard.");
    }
  }

  if (!checked) {
    return (
      <div className="h-9 w-48 rounded-xl bg-white/5 animate-pulse shrink-0" />
    );
  }

  if (!loggedIn) {
    return (
      <div className="flex flex-col items-start md:items-end gap-1.5 shrink-0">
        <Link
          href="/login"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-orange-500/15 hover:bg-orange-500/25 border border-orange-400/35 text-orange-200 text-xs font-semibold transition-colors"
        >
          <Lock className="h-3.5 w-3.5" />
          Log in to install MCP
        </Link>
        <span className="text-[10px] text-zinc-500">
          MCP requires a persisted authenticated token
        </span>
      </div>
    );
  }

  return (
    <div className="flex flex-col items-start md:items-end gap-1.5 shrink-0">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={handleDownloadConfig}
          disabled={busy}
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-400/35 text-emerald-200 text-xs font-semibold disabled:opacity-50 transition-colors"
        >
          <Download className="h-3.5 w-3.5" />
          {busy ? "Generating…" : "Download MCP Config"}
        </button>
        <button
          type="button"
          onClick={handleCopyUrl}
          title="Copy live /mcp endpoint URL"
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-surface hover:bg-white/10 border border-white/15 text-zinc-300 text-xs font-medium transition-colors"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-emerald-300" />
              Copied
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              Copy URL
            </>
          )}
        </button>
      </div>
      {error && (
        <span role="alert" className="text-[10px] text-red-300">
          {error}
        </span>
      )}
    </div>
  );
}
