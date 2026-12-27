import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  Flame,
  Leaf,
  Menu,
  MessageSquare,
  Plug,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  UtensilsCrossed,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { McpArchitectureDiagram } from "@/components/McpArchitectureDiagram";

const CUISINE_CARDS = [
  {
    title: "South Indian Classics",
    subtitle: "Crisp masala dosas, steaming sambar, fresh coconut & tomato chutneys",
    image: "/images/cuisine-south-indian.jpg",
    tag: "Veg & Jain Friendly",
    prompt: "Find crispy South Indian vegetarian meals nearby",
  },
  {
    title: "North Indian Comfort",
    subtitle: "Velvety paneer tikka masala, charred butter naan & aromatic biryanis",
    image: "/images/cuisine-north-indian.jpg",
    tag: "Rich Curries",
    prompt: "Suggest paneer dishes with naan under ₹400",
  },
  {
    title: "Gourmet Street Chaat",
    subtitle: "Tangy tamarind, ruby pomegranate, crispy sev & cool mint drizzle",
    image: "/images/cuisine-street-chaat.jpg",
    tag: "Quick Bites",
    prompt: "Something spicy and tangy under ₹300",
  },
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    icon: MessageSquare,
    title: "Tell Genie what you crave",
    desc: "Describe a mood, dish, budget, or dietary restriction in plain English.",
  },
  {
    step: "02",
    icon: UtensilsCrossed,
    title: "Real menu discovery",
    desc: "Genie searches 120 restaurants and 3,000 dishes with opening-hours awareness.",
  },
  {
    step: "03",
    icon: ShieldCheck,
    title: "Rules checked on the server",
    desc: "Diet, allergens, and budget are enforced deterministically before adding to cart.",
  },
  {
    step: "04",
    icon: CheckCircle2,
    title: "Confirm & track",
    desc: "Full price breakdown and single-use confirmation before any order is placed.",
  },
];

const MCP_TOOLS = [
  { name: "search_restaurants", desc: "Filter by city, cuisine, open hours & veg availability" },
  { name: "get_menu", desc: "Structured dishes with diet, spice, allergens & prices" },
  { name: "add_to_cart", desc: "Guardrail-checked cart updates bound to your token" },
  { name: "view_cart", desc: "Server-computed cart items and subtotal" },
  { name: "preview_order", desc: "Issues 5-min single-use confirmation & ETA" },
  { name: "place_order", desc: "Atomic order creation with high-value approval gate" },
  { name: "track_order", desc: "Simulated lifecycle milestones and history" },
  { name: "cancel_order", desc: "Safe cancellation with inventory release" },
];

export default function LandingPage() {
  return (
    <div className="min-h-dvh flex flex-col bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-30 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="mx-auto max-w-6xl px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <Link href="/" className="shrink-0">
            <BrandLogo size="md" />
          </Link>

          <nav className="hidden md:flex items-center gap-6 text-sm text-zinc-300">
            <a href="#cuisines" className="hover:text-white transition-colors">Cuisines</a>
            <a href="#how-it-works" className="hover:text-white transition-colors">How it works</a>
            <a href="#mcp" className="hover:text-white transition-colors">MCP Platform</a>
          </nav>

          <div className="hidden sm:flex items-center gap-2.5 text-sm">
            <Link href="/login" className="px-4 py-2 rounded-lg text-zinc-200 hover:text-white hover:bg-white/5 transition-colors">
              Log in
            </Link>
            <Link href="/signup" className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-night font-semibold transition-colors shadow-[0_6px_20px_-6px_rgba(255,178,36,0.6)]">
              Get started
            </Link>
          </div>

          <details className="sm:hidden group">
            <summary aria-label="Menu" className="list-none p-2.5 cursor-pointer rounded-lg hover:bg-white/5">
              <Menu className="h-6 w-6 group-open:hidden" />
              <X className="h-6 w-6 hidden group-open:block" />
            </summary>
            <nav className="absolute inset-x-0 top-16 z-40 bg-surface border-b border-white/10 p-4 flex flex-col gap-2 shadow-2xl">
              <a href="#cuisines" className="py-2.5 px-3 rounded-lg hover:bg-white/5 text-sm text-zinc-200">Cuisines</a>
              <a href="#how-it-works" className="py-2.5 px-3 rounded-lg hover:bg-white/5 text-sm text-zinc-200">How it works</a>
              <a href="#mcp" className="py-2.5 px-3 rounded-lg hover:bg-white/5 text-sm text-zinc-200">MCP Platform</a>
              <div className="pt-2 border-t border-white/10 flex flex-col gap-2">
                <Link href="/login" className="py-3 text-center rounded-lg border border-white/15">Log in</Link>
                <Link href="/signup" className="py-3 text-center rounded-lg bg-orange-500 text-night font-semibold">Get started</Link>
              </div>
            </nav>
          </details>
        </div>
      </header>

      <main className="flex-1 w-full">
        {/* Hero */}
        <section className="relative overflow-x-clip">
          <div className="mx-auto max-w-6xl px-4 sm:px-8 pt-10 pb-14 sm:pt-16 sm:pb-20 grid lg:grid-cols-[1.08fr_1fr] gap-10 lg:gap-12 items-center">
            <div className="animate-fade-up">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-orange-500/10 border border-orange-400/25 text-xs font-medium text-orange-200 mb-6">
                <Sparkles className="h-3.5 w-3.5 text-orange-400" />
                MCP-Native AI Food Concierge · India AI Open
              </div>
              <h1 className="text-[2.45rem] leading-[1.04] sm:text-6xl xl:text-[4.15rem] font-extrabold text-white">
                Your food. Your rules.{" "}
                <span className="bg-gradient-to-r from-orange-300 via-orange-400 to-amber-200 bg-clip-text text-transparent">
                  Your Genie.
                </span>
              </h1>
              <p className="mt-5 text-base sm:text-lg text-zinc-300/90 max-w-xl leading-relaxed">
                Tell Genie what you&apos;re craving. It discovers restaurants, enforces your diet,
                allergens, and budget on the server, builds your cart, and confirms every order
                before placing it.
              </p>
              <div className="mt-7 flex flex-col sm:flex-row gap-3">
                <Link
                  href="/chat"
                  className="inline-flex items-center justify-center gap-2 px-7 py-3.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night font-semibold transition-all shadow-[0_12px_30px_-10px_rgba(255,178,36,0.65)]"
                >
                  Start ordering
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/signup"
                  className="inline-flex items-center justify-center px-7 py-3.5 rounded-xl border border-white/15 bg-white/[0.03] hover:bg-white/[0.07] font-medium transition-colors"
                >
                  Create account
                </Link>
              </div>

              {/* Compact factual stats */}
              <dl className="mt-9 pt-7 border-t border-white/10 grid grid-cols-2 sm:grid-cols-4 gap-5">
                {[
                  { label: "Restaurants", value: "120" },
                  { label: "Dishes", value: "3,000" },
                  { label: "MCP Tools", value: "8" },
                  { label: "Cities", value: "6" },
                ].map((stat) => (
                  <div key={stat.label}>
                    <dt className="text-xs text-zinc-400">{stat.label}</dt>
                    <dd className="text-2xl font-bold text-white mt-0.5">{stat.value}</dd>
                  </div>
                ))}
              </dl>
            </div>

            {/* Layered Food Photography + Live Example Card */}
            <div className="relative animate-fade-up-delay">
              <div className="absolute -inset-3 rounded-[2rem] bg-gradient-to-tr from-orange-500/20 via-transparent to-purple-500/20 blur-2xl pointer-events-none" aria-hidden="true" />
              <div className="relative rounded-3xl overflow-hidden border border-white/12 shadow-[0_24px_60px_-20px_rgba(0,0,0,0.85)] bg-surface">
                <div className="relative aspect-[4/3] overflow-hidden">
                  <img
                    src="/images/hero-feast.jpg"
                    alt="Overhead editorial feast of saffron paneer biryani, crispy masala dosa, garlic naan, and chutneys"
                    className="w-full h-full object-cover"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-night via-night/25 to-transparent" aria-hidden="true" />
                  <div className="absolute top-3.5 left-3.5 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-night/75 backdrop-blur-sm border border-emerald-400/35 text-[11px] font-medium text-emerald-200">
                    <Leaf className="h-3 w-3 text-emerald-400" />
                    Guardrails Active
                  </div>
                  <div className="absolute top-3.5 right-3.5 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-night/75 backdrop-blur-sm border border-white/15 text-[11px] text-zinc-200">
                    <Clock className="h-3 w-3 text-orange-400" />
                    Simulated ETA
                  </div>
                </div>

                {/* Embedded example conversation flow */}
                <figure className="p-4 sm:p-5 -mt-12 relative z-10 space-y-3">
                  <div className="rounded-2xl bg-night/90 backdrop-blur-md border border-white/12 p-4 space-y-3 shadow-xl">
                    <p className="ml-auto w-fit max-w-[90%] rounded-2xl rounded-br-sm bg-orange-500 text-night px-3.5 py-2 text-sm font-semibold">
                      Spicy food under ₹300, no peanuts.
                    </p>
                    <ol className="space-y-1.5 text-xs text-zinc-300 border-l-2 border-emerald-400/50 pl-3">
                      <li className="flex items-center gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                        Searches open menus within ₹300 total budget
                      </li>
                      <li className="flex items-center gap-2">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0" />
                        Blocks peanut &amp; unknown-allergen items server-side
                      </li>
                      <li className="flex items-center gap-2">
                        <ShoppingBag className="h-3.5 w-3.5 text-orange-400 shrink-0" />
                        Builds cart &amp; asks for explicit confirmation
                      </li>
                    </ol>
                  </div>
                  <figcaption className="text-[11px] text-zinc-400 px-1">
                    Example request showing how Twiggy Genie processes constraints safely.
                  </figcaption>
                </figure>
              </div>
            </div>
          </div>
        </section>

        {/* Cuisine Discovery Showcase */}
        <section id="cuisines" className="mx-auto max-w-6xl px-4 sm:px-8 py-12 sm:py-16 border-t border-white/10">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
            <div>
              <p className="text-xs font-semibold uppercase tracking-widest text-orange-400 mb-2">
                Curated Catalog
              </p>
              <h2 className="text-2xl sm:text-4xl font-bold text-white">
                Explore menus across 6 Indian cities
              </h2>
            </div>
            <Link href="/chat" className="inline-flex items-center gap-1.5 text-sm font-medium text-orange-300 hover:text-orange-200">
              Ask Genie for a recommendation
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {CUISINE_CARDS.map((card) => (
              <Link
                key={card.title}
                href="/chat"
                className="group rounded-2xl overflow-hidden card-elevated card-interactive flex flex-col"
              >
                <div className="relative aspect-[4/3] overflow-hidden bg-night">
                  <img
                    src={card.image}
                    alt={card.title}
                    className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-surface/90 via-transparent to-transparent" aria-hidden="true" />
                  <span className="absolute bottom-3 left-3 inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-night/80 backdrop-blur-sm border border-orange-400/25 text-[11px] font-medium text-orange-200">
                    <Flame className="h-3 w-3 text-orange-400" />
                    {card.tag}
                  </span>
                </div>
                <div className="p-5 flex-1 flex flex-col">
                  <h3 className="text-lg font-semibold text-white group-hover:text-orange-300 transition-colors">
                    {card.title}
                  </h3>
                  <p className="text-sm text-zinc-400 mt-1.5 leading-relaxed flex-1">
                    {card.subtitle}
                  </p>
                  <p className="mt-4 pt-3 border-t border-white/10 text-xs text-zinc-300 flex items-center justify-between gap-2">
                    <span className="truncate italic">&ldquo;{card.prompt}&rdquo;</span>
                    <ArrowRight className="h-3.5 w-3.5 text-orange-400 shrink-0 transition-transform group-hover:translate-x-0.5" />
                  </p>
                </div>
              </Link>
            ))}
          </div>
        </section>

        {/* How It Works */}
        <section id="how-it-works" className="mx-auto max-w-6xl px-4 sm:px-8 py-12 sm:py-16 border-t border-white/10">
          <div className="max-w-2xl mb-9">
            <p className="text-xs font-semibold uppercase tracking-widest text-orange-400 mb-2">
              How It Works
            </p>
            <h2 className="text-2xl sm:text-4xl font-bold text-white">
              From craving to confirmed order in four steps
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {WORKFLOW_STEPS.map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.step} className="rounded-2xl card-elevated p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="h-10 w-10 rounded-xl bg-orange-500/15 border border-orange-400/25 flex items-center justify-center text-orange-300">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="font-mono text-xs text-zinc-500">{item.step}</span>
                  </div>
                  <h3 className="font-semibold text-white">{item.title}</h3>
                  <p className="text-sm text-zinc-400 leading-relaxed">{item.desc}</p>
                </div>
              );
            })}
          </div>
        </section>

        {/* MCP Architecture Section */}
        <section id="mcp" className="mx-auto max-w-6xl px-4 sm:px-8 py-12 sm:py-16 border-t border-white/10 space-y-8">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-emerald-300 mb-2">
              <Plug className="h-3.5 w-3.5" />
              Model Context Protocol
            </div>
            <h2 className="text-2xl sm:text-4xl font-bold text-white">
              One commerce backend. Eight MCP tools.
            </h2>
            <p className="text-zinc-400 mt-3 leading-relaxed">
              Food ordering shouldn&apos;t be trapped inside one UI. Twiggy Genie exposes its
              complete guardrail-enforced ordering engine over Streamable HTTP <code className="text-orange-300 bg-white/5 px-1.5 py-0.5 rounded text-xs">/mcp</code> with
              typed schemas and native error signaling.
            </p>
          </div>

          <McpArchitectureDiagram />

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {MCP_TOOLS.map((tool) => (
              <div key={tool.name} className="rounded-xl bg-surface/80 border border-white/10 p-4 hover:border-orange-400/30 transition-colors">
                <p className="font-mono text-xs font-semibold text-orange-300">{tool.name}</p>
                <p className="text-xs text-zinc-400 mt-1.5 leading-relaxed">{tool.desc}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="mx-auto max-w-6xl px-4 sm:px-8 py-10 sm:py-14">
          <div className="relative overflow-hidden rounded-3xl card-elevated p-7 sm:p-12 border border-orange-400/20">
            <div className="absolute -right-24 -top-24 h-64 w-64 rounded-full bg-orange-500/15 blur-3xl pointer-events-none" aria-hidden="true" />
            <div className="relative flex flex-col lg:flex-row lg:items-center justify-between gap-6">
              <div className="max-w-xl">
                <h2 className="text-2xl sm:text-3xl font-bold text-white">
                  Ready to order with rules that actually stick?
                </h2>
                <p className="text-zinc-300/85 mt-2 text-sm sm:text-base">
                  Set your diet, allergens, and budget once — Genie enforces them across every
                  chat turn, cart update, and order confirmation.
                </p>
              </div>
              <div className="flex flex-col sm:flex-row gap-3 shrink-0">
                <Link
                  href="/chat"
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-xl bg-orange-500 hover:bg-orange-600 text-night font-semibold transition-colors"
                >
                  Open Genie Chat
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/signup"
                  className="inline-flex items-center justify-center px-6 py-3 rounded-xl border border-white/15 hover:bg-white/5 font-medium transition-colors"
                >
                  Create free account
                </Link>
              </div>
            </div>
          </div>

          <p className="text-xs text-zinc-500 mt-6 max-w-3xl">
            Demo disclosure: inventory counts, delivery estimates, rider locations, and order
            tracking are simulated — not connected to live restaurant POS systems or GPS networks.
          </p>
        </section>
      </main>

      <footer className="border-t border-white/10 bg-night/70">
        <div className="mx-auto max-w-6xl px-4 sm:px-8 py-8 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-6 text-sm">
          <div>
            <BrandLogo size="sm" showTagline />
            <p className="text-xs text-zinc-500 mt-2">
              Built for India AI Open Round 2 · Remote MCP Streamable HTTP
            </p>
          </div>
          <div className="flex flex-wrap gap-x-6 gap-y-2 text-xs text-zinc-400">
            <Link href="/chat" className="hover:text-white">Chat</Link>
            <Link href="/orders" className="hover:text-white">Orders</Link>
            <Link href="/profile" className="hover:text-white">Profile</Link>
            <Link href="/login" className="hover:text-white">Log in</Link>
            <Link href="/signup" className="hover:text-white">Sign up</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
