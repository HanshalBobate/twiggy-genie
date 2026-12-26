import Link from "next/link";
import { ArrowRight, ShieldCheck, Sparkles, UtensilsCrossed } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen flex flex-col bg-[#0b0c10] text-zinc-100">
      <header className="border-b border-white/10 px-3 sm:px-8 py-3.5 sm:py-4 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 shrink-0">
          <div className="h-8 w-8 sm:h-9 sm:w-9 rounded-xl bg-orange-500/15 border border-orange-500/30 flex items-center justify-center text-orange-400 shrink-0">
            <Sparkles className="h-4 w-4 sm:h-5 sm:w-5" />
          </div>
          <span className="font-semibold text-base sm:text-lg tracking-tight whitespace-nowrap">Twiggy Genie</span>
        </div>
        <div className="flex items-center gap-1.5 sm:gap-3 shrink-0">
          <Link
            href="/login"
            className="px-2.5 sm:px-4 py-2 text-xs sm:text-sm font-medium text-zinc-300 hover:text-white transition-colors whitespace-nowrap"
          >
            Log in
          </Link>
          <Link
            href="/signup"
            className="px-3 sm:px-4 py-2 text-xs sm:text-sm font-medium rounded-xl bg-orange-500 hover:bg-orange-600 text-white transition-colors whitespace-nowrap"
          >
            Get started
          </Link>
        </div>
      </header>

      <main className="flex-1 flex flex-col items-center justify-center px-4 py-16 text-center max-w-4xl mx-auto">
        <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-orange-500/10 border border-orange-500/20 text-orange-300 text-xs font-medium mb-6">
          <Sparkles className="h-3.5 w-3.5" />
          Personal Food Concierge
        </div>

        <h1 className="text-4xl sm:text-6xl font-bold tracking-tight text-white mb-4">
          Your food. Your rules.{" "}
          <span className="text-orange-400">Your Genie.</span>
        </h1>

        <p className="text-base sm:text-lg text-zinc-400 max-w-2xl mb-10">
          Tell Genie what you&apos;re craving. It discovers restaurants, respects your diet
          and allergens, builds your cart, and confirms every order before placing it.
        </p>

        <div className="flex flex-col sm:flex-row items-center gap-4 w-full sm:w-auto">
          <Link
            href="/chat"
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-3.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white font-medium transition-colors"
          >
            Open Genie Concierge
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/signup"
            className="w-full sm:w-auto inline-flex items-center justify-center px-6 py-3.5 rounded-xl bg-[#13151b] hover:bg-[#1a1d26] border border-white/10 text-zinc-200 font-medium transition-colors"
          >
            Create Account
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mt-16 w-full text-left">
          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10">
            <UtensilsCrossed className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">120+ Restaurants</h2>
            <p className="text-sm text-zinc-400">
              Curated menus across 6 cities with simulated inventory and estimated delivery times.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10">
            <ShieldCheck className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">Strict Guardrails</h2>
            <p className="text-sm text-zinc-400">
              Server-side enforcement of veg, Jain, eggetarian, allergen, and budget rules.
            </p>
          </div>
          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10">
            <Sparkles className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">Explicit Confirmation</h2>
            <p className="text-sm text-zinc-400">
              Full price breakdown and single-use confirmation before any order is placed.
            </p>
          </div>
        </div>
        <p className="text-xs text-zinc-500 mt-10 max-w-xl">
          Demo disclosure: inventory counts, delivery estimates, rider locations, and order
          tracking are simulated — not connected to live restaurant POS systems or GPS networks.
        </p>
      </main>
    </div>
  );
}
