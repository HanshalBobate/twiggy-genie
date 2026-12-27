"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Check, Copy, Plus, ShoppingBag, Users } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

interface GroupSummary {
  id: number;
  share_code: string;
  share_path: string;
  title: string;
  status: string;
  restaurant_id: string | null;
  restaurant: { id: string; name: string; city: string } | null;
  participant_count: number;
  items: { id: number }[];
  total_paise: number;
}

interface RestaurantOption {
  id: string;
  name: string;
  city: string;
  cuisine: string;
}

export default function GroupOrdersPage() {
  const router = useRouter();
  const [groups, setGroups] = useState<GroupSummary[]>([]);
  const [restaurants, setRestaurants] = useState<RestaurantOption[]>([]);
  const [title, setTitle] = useState("Friday Dinner with Friends");
  const [restaurantId, setRestaurantId] = useState("");
  const [note, setNote] = useState("");
  const [creating, setCreating] = useState(false);
  const [copiedCode, setCopiedCode] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const [grRes, rRes] = await Promise.all([
      fetch("/api/proxy/group-orders"),
      fetch("/api/proxy/restaurants?limit=30"),
    ]);
    if (grRes.status === 401) {
      router.push("/login");
      return;
    }
    if (grRes.ok) setGroups(await grRes.json());
    if (rRes.ok) {
      const rd = await rRes.json();
      setRestaurants(rd.items || rd.restaurants || []);
    }
  }, [router]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const res = await fetch("/api/proxy/group-orders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: title.trim() || "Group Order",
          restaurant_id: restaurantId || null,
          note: note.trim() || null,
        }),
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        setError(typeof d.detail === "string" ? d.detail : "Could not create group order.");
        return;
      }
      const created: GroupSummary = await res.json();
      router.push(`/group/${created.share_code}`);
    } finally {
      setCreating(false);
    }
  }

  function copyLink(code: string) {
    const url = `${window.location.origin}/group/${code}`;
    navigator.clipboard?.writeText(url).catch(() => {});
    setCopiedCode(code);
    setTimeout(() => setCopiedCode(null), 2000);
  }

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              href="/chat"
              aria-label="Back to chat"
              className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h1 className="text-lg sm:text-xl font-bold text-white flex items-center gap-2 truncate">
              <Users className="h-5 w-5 text-orange-400 shrink-0" />
              Group Orders
            </h1>
          </div>
          <Link href="/" className="hidden sm:block shrink-0">
            <BrandLogo size="sm" />
          </Link>
        </div>
      </header>

      <main className="px-4 sm:px-6 py-8 max-w-5xl mx-auto grid grid-cols-1 lg:grid-cols-[1fr_1.35fr] gap-6 items-start">
        <form onSubmit={handleCreate} className="p-5 sm:p-6 rounded-2xl card-elevated space-y-4">
          <div>
            <h2 className="font-semibold text-white">Start a Shared Order</h2>
            <p className="text-xs text-zinc-400 mt-1">
              Share one link — friends add their own items with no signup needed. You review &amp; confirm checkout.
            </p>
          </div>
          {error && (
            <div role="alert" className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300">
              {error}
            </div>
          )}
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Room Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              required
              className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-sm text-white focus:border-orange-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Restaurant (optional — locks on first item)</label>
            <select
              value={restaurantId}
              onChange={(e) => setRestaurantId(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-sm text-white focus:border-orange-500 focus:outline-none"
            >
              <option value="">Any (let first friend pick)</option>
              {restaurants.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name} — {r.city} ({r.cuisine})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-zinc-400 mb-1">Note for friends (optional)</label>
            <input
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Ordering at 8 PM — add your dishes!"
              className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-sm text-white focus:border-orange-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={creating}
            className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-night text-sm font-semibold inline-flex items-center justify-center gap-1.5 transition-colors"
          >
            <Plus className="h-4 w-4" />
            {creating ? "Creating..." : "Create shareable link"}
          </button>
        </form>

        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-zinc-300">Your Group Rooms ({groups.length})</h2>
          {groups.length === 0 ? (
            <div className="p-8 rounded-2xl card-elevated text-center text-sm text-zinc-400">
              No group orders yet. Create one on the left to invite friends!
            </div>
          ) : (
            groups.map((g) => (
              <div key={g.id} className="p-4 sm:p-5 rounded-2xl card-elevated space-y-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link href={`/group/${g.share_code}`} className="font-semibold text-white hover:text-orange-300 transition-colors">
                      {g.title}
                    </Link>
                    <p className="text-xs text-zinc-400 mt-0.5">
                      {g.restaurant ? `${g.restaurant.name} (${g.restaurant.city})` : "Restaurant not locked yet"} ·{" "}
                      {g.participant_count} friend{g.participant_count === 1 ? "" : "s"} · {g.items.length} item{g.items.length === 1 ? "" : "s"}
                    </p>
                  </div>
                  <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${
                    g.status === "OPEN"
                      ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-300"
                      : "bg-orange-500/15 border-orange-400/35 text-orange-300"
                  }`}>
                    {g.status}
                  </span>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-white/10">
                  <span className="text-sm font-mono font-bold text-orange-200">
                    ₹{(g.total_paise / 100).toFixed(2)}
                  </span>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => copyLink(g.share_code)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-zinc-200"
                    >
                      {copiedCode === g.share_code ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                      {copiedCode === g.share_code ? "Copied!" : "Copy link"}
                    </button>
                    <Link
                      href={`/group/${g.share_code}`}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-orange-500/15 border border-orange-400/30 text-xs font-medium text-orange-200 hover:bg-orange-500/25"
                    >
                      <ShoppingBag className="h-3.5 w-3.5" />
                      Open room
                    </Link>
                  </div>
                </div>
              </div>
            ))
          )}
        </section>
      </main>
    </div>
  );
}
