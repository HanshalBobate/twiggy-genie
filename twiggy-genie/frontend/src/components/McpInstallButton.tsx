"use client";

import { useState } from "react";
import { Check, Copy, Download } from "lucide-react";

export function McpInstallButton() {
  const [copied, setCopied] = useState(false);

  function getMcpUrl(): string {
    if (typeof window === "undefined") return "https://your-domain/mcp";
    return `${window.location.origin}/mcp`;
  }

  function handleDownloadConfig() {
    const mcpUrl = getMcpUrl();
    const config = {
      mcpServers: {
        "twiggy-genie": {
          url: mcpUrl,
          transport: "streamable-http",
          headers: {
            Authorization: "Bearer YOUR_TWIGGY_GENIE_TOKEN",
          },
        },
      },
      _instructions: {
        get_token: `POST ${mcpUrl.replace(/\/mcp$/, "")}/api/eval/token with {"diet":"veg","allergens":[],"city":"Pune","budget":500}`,
        compatible_with: [
          "Claude Desktop",
          "Cursor",
          "Windsurf",
          "VS Code MCP",
          "MCP Inspector",
        ],
      },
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
  }

  async function handleCopyUrl() {
    try {
      await navigator.clipboard.writeText(getMcpUrl());
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard denial
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 shrink-0">
      <button
        type="button"
        onClick={handleDownloadConfig}
        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-400/35 text-emerald-200 text-xs font-semibold transition-colors"
      >
        <Download className="h-3.5 w-3.5" />
        Download MCP Config
      </button>
      <button
        type="button"
        onClick={handleCopyUrl}
        title="Copy /mcp endpoint URL"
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
  );
}
