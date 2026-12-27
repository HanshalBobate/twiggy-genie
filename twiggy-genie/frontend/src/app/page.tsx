import Link from "next/link";
import { Menu, ShieldCheck, Sparkles, UtensilsCrossed, X } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-dvh flex flex-col bg-night text-zinc-100">
      <header className="relative border-b border-white/10">
        <div className="mx-auto max-w-6xl px-4 sm:px-8 h-16 flex items-center justify-between">
          <span className="font-bold text-lg">Twiggy Genie</span>
          <nav className="hidden sm:flex items-center gap-3 text-sm">
            <Link href="/login" className="px-4 py-2 text-zinc-300 hover:text-white">Log in</Link>
            <Link href="/signup" className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-night font-semibold">Get started</Link>
          </nav>
          <details className="sm:hidden group">
            <summary aria-label="Menu" className="list-none p-2.5 cursor-pointer">
              <Menu className="h-6 w-6 group-open:hidden" />
              <X className="h-6 w-6 hidden group-open:block" />
            </summary>
            <nav className="absolute inset-x-0 top-16 z-20 bg-surface border-b border-white/10 p-4 flex flex-col gap-2">
              <Link href="/login" className="py-3 text-center rounded-lg border border-white/15">Log in</Link>
              <Link href="/signup" className="py-3 text-center rounded-lg bg-orange-500 text-night font-semibold">Get started</Link>
            </nav>
          </details>
        </div>
      </header>

      <main className="flex-1 w-full max-w-6xl mx-auto px-4 sm:px-8">
        <section className="grid lg:grid-cols-[1.15fr_1fr] gap-10 items-center py-12 sm:py-20">
          <div>
            <h1 className="text-[2.6rem] leading-[1.02] sm:text-6xl xl:text-7xl font-extrabold text-white">
              Your food. Your rules. Your Genie.
            </h1>
            <p className="mt-6 text-lg text-zinc-400 max-w-xl">
              Tell Genie what you&apos;re craving. It discovers restaurants, respects your diet
              and allergens, builds your cart, and confirms every order before placing it.
            </p>
            <div className="mt-8 flex flex-col sm:flex-row gap-3">
              <Link href="/chat" className="px-7 py-3.5 text-center rounded-lg bg-orange-500 hover:bg-orange-600 text-night font-semibold">
                Start ordering
              </Link>
              <Link href="/signup" className="px-7 py-3.5 text-center rounded-lg border border-white/15 hover:bg-white/5">
                Create account
              </Link>
            </div>
          </div>
          <figure className="rounded-3xl bg-surface p-5 sm:p-7 space-y-4">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-orange-500 text-night px-4 py-3 font-medium">
              Spicy food under ₹300, no peanuts.
            </p>
            <ol className="border-l-2 border-emerald-300/50 pl-4 space-y-3 text-sm text-zinc-300">
              <li>Searches menus within your budget</li>
              <li>Applies your diet and allergen rules</li>
              <li>Adds your choice to the cart</li>
              <li>Waits for your confirmation before ordering</li>
            </ol>
            <figcaption className="text-xs text-zinc-500">An example of how a request is handled.</figcaption>
          </figure>
        </section>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-8 pb-4 border-t border-white/10 pt-10">
          <div>
            <UtensilsCrossed className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">120+ Restaurants</h2>
            <p className="text-sm text-zinc-400">
              Curated menus across 6 cities with simulated inventory and estimated delivery times.
            </p>
          </div>
          <div>
            <ShieldCheck className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">Strict Guardrails</h2>
            <p className="text-sm text-zinc-400">
              Server-side enforcement of veg, Jain, eggetarian, allergen, and budget rules.
            </p>
          </div>
          <div>
            <Sparkles className="h-5 w-5 text-orange-400 mb-3" />
            <h2 className="font-semibold text-white mb-1">Explicit Confirmation</h2>
            <p className="text-sm text-zinc-400">
              Full price breakdown and single-use confirmation before any order is placed.
            </p>
          </div>
        </div>
        <p className="text-xs text-zinc-500 mt-8 mb-10 max-w-xl">
          Demo disclosure: inventory counts, delivery estimates, rider locations, and order
          tracking are simulated — not connected to live restaurant POS systems or GPS networks.
        </p>
      </main>
      <footer className="border-t border-white/10 px-4 py-6 text-center text-sm text-zinc-500">
        Twiggy Genie, an AI food concierge
      </footer>
    </div>
  );
}
