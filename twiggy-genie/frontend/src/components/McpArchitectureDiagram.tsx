import { ArrowRight, Bot, Database, Plug, ShieldCheck } from "lucide-react";

const NODES = [
  {
    icon: Bot,
    title: "AI Assistants & Web UI",
    subtitle: "Twiggy Chat · External MCP Clients",
    accent: "text-orange-300 bg-orange-500/15 border-orange-400/30",
  },
  {
    icon: Plug,
    title: "Remote MCP /mcp",
    subtitle: "Streamable HTTP · Bearer Auth · 8 Tools",
    accent: "text-amber-200 bg-amber-500/15 border-amber-400/30",
  },
  {
    icon: ShieldCheck,
    title: "Server Guardrails",
    subtitle: "Diet · Allergens · Budget · Confirmations",
    accent: "text-emerald-300 bg-emerald-500/15 border-emerald-400/30",
  },
  {
    icon: Database,
    title: "Commerce & Logistics",
    subtitle: "120 Restaurants · 3,000 Dishes · SQLite",
    accent: "text-purple-200 bg-purple-500/15 border-purple-400/30",
  },
];

export function McpArchitectureDiagram() {
  return (
    <div className="rounded-2xl card-elevated p-5 sm:p-7">
      <div className="grid grid-cols-1 md:grid-cols-[1fr_auto_1fr_auto_1fr_auto_1fr] gap-3 md:gap-2 items-center">
        {NODES.map((node, idx) => {
          const Icon = node.icon;
          return (
            <div key={node.title} className="contents">
              <div className="rounded-xl bg-night/80 border border-white/10 p-4 flex flex-col gap-2.5 h-full">
                <span className={`h-9 w-9 rounded-lg border flex items-center justify-center ${node.accent}`}>
                  <Icon className="h-4.5 w-4.5" />
                </span>
                <div>
                  <p className="text-sm font-semibold text-white">{node.title}</p>
                  <p className="text-xs text-zinc-400 mt-0.5 leading-relaxed">{node.subtitle}</p>
                </div>
              </div>
              {idx < NODES.length - 1 && (
                <div className="hidden md:flex items-center justify-center text-orange-400/60" aria-hidden="true">
                  <ArrowRight className="h-4 w-4" />
                </div>
              )}
            </div>
          );
        })}
      </div>
      <div className="mt-4 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-xs text-zinc-400">
        <span>Every caller — web chat or external assistant — passes through identical server-side checks.</span>
        <span className="inline-flex items-center gap-1.5 text-emerald-300 font-medium">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          Zero user_id spoofing · Token-bound identity
        </span>
      </div>
    </div>
  );
}
