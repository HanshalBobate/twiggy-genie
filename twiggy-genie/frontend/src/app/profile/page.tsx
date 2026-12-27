"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Check, Egg, Flame, Leaf, Save, ShieldCheck, Sprout, User as UserIcon } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import type { User } from "@/lib/types";

const DIET_OPTIONS = [
  { value: "veg", label: "Vegetarian", desc: "Plant & dairy", icon: Leaf },
  { value: "jain", label: "Jain", desc: "No root veg", icon: Sprout },
  { value: "eggetarian", label: "Eggetarian", desc: "Veg + eggs", icon: Egg },
  { value: "nonveg", label: "Non-Veg", desc: "All cuisines", icon: Flame },
] as const;

const COMMON_ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"];

export default function ProfilePage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [fullName, setFullName] = useState("");
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [allergens, setAllergens] = useState("");
  const [city, setCity] = useState("");
  const [address, setAddress] = useState("");
  const [budget, setBudget] = useState("");
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      const res = await fetch("/api/proxy/auth/me");
      if (res.status === 401) {
        router.push("/login");
        return;
      }
      if (res.ok) {
        const data: User = await res.json();
        setUser(data);
        setFullName(data.full_name || "");
        setDiet(data.profile?.diet || "veg");
        setAllergens((data.profile?.allergens || []).join(", "));
        setCity(data.profile?.city || "");
        setAddress(data.profile?.address || "");
        setBudget(
          data.profile?.budget_paise != null ? String(Math.round(data.profile.budget_paise / 100)) : ""
        );
      }
    }
    load();
  }, [router]);

  const activeAllergenSet = new Set(
    allergens
      .split(",")
      .map((s) => s.trim().toLowerCase())
      .filter(Boolean)
  );

  function toggleAllergen(item: string) {
    const next = new Set(activeAllergenSet);
    if (next.has(item)) next.delete(item);
    else next.add(item);
    setAllergens(Array.from(next).join(", "));
  }

  async function handleSave(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      const body: Record<string, unknown> = {
        full_name: fullName.trim() || null,
        diet,
        allergens: allergens
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
        city: city.trim() || null,
        address: address.trim() || null,
      };
      if (budget.trim()) {
        const parsed = Number(budget);
        if (Number.isFinite(parsed) && parsed >= 0) {
          body.budget = Math.round(parsed);
        }
      }
      const res = await fetch("/api/proxy/auth/me", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (res.ok) {
        const updated: User = await res.json();
        setUser(updated);
        setStatusMsg("Profile saved.");
      } else {
        setStatusMsg("Could not save profile changes.");
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              href="/chat"
              aria-label="Back to chat"
              className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h1 className="text-lg sm:text-xl font-bold text-white truncate">Profile &amp; Preferences</h1>
          </div>
          <Link href="/" className="hidden sm:block shrink-0">
            <BrandLogo size="sm" />
          </Link>
        </div>
      </header>

      <main className="px-4 sm:px-6 py-8 max-w-3xl mx-auto">
        {!user ? (
          <div className="space-y-4">
            <div className="h-24 rounded-2xl bg-surface animate-pulse" />
            <div className="h-80 rounded-2xl bg-surface animate-pulse" />
          </div>
        ) : (
          <form onSubmit={handleSave} className="space-y-5 animate-fade-up">
            {/* Profile identity banner */}
            <div className="p-5 sm:p-6 rounded-2xl card-elevated flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-4 min-w-0">
                <div className="h-14 w-14 rounded-2xl bg-gradient-to-br from-orange-400/25 to-purple-500/20 border border-orange-400/35 flex items-center justify-center text-orange-300 shrink-0">
                  <UserIcon className="h-7 w-7" />
                </div>
                <div className="min-w-0">
                  <p className="text-lg font-bold text-white truncate">{user.full_name || "Twiggy User"}</p>
                  <p className="text-sm text-zinc-400 truncate">{user.email}</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5 text-[11px]">
                <span className="px-2.5 py-1 rounded-full bg-emerald-500/12 border border-emerald-400/30 text-emerald-200 font-medium capitalize">
                  {diet}
                </span>
                {budget.trim() && (
                  <span className="px-2.5 py-1 rounded-full bg-orange-500/12 border border-orange-400/30 text-orange-200 font-medium">
                    ₹{budget} budget
                  </span>
                )}
              </div>
            </div>

            <div className="p-5 sm:p-6 rounded-2xl card-elevated space-y-5 text-sm">
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1.5">Full Name</label>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-white focus:border-orange-500 focus:outline-none"
                />
              </div>

              {/* Visual Diet Selector Cards */}
              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-2">Diet Preference</label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 mb-2">
                  {DIET_OPTIONS.map((opt) => {
                    const Icon = opt.icon;
                    const selected = diet === opt.value;
                    return (
                      <button
                        key={opt.value}
                        type="button"
                        onClick={() => setDiet(opt.value)}
                        aria-pressed={selected}
                        className={`p-3 rounded-xl border text-left transition-all ${
                          selected
                            ? "bg-orange-500/15 border-orange-400/50 text-white shadow-[0_0_16px_-6px_rgba(255,178,36,0.5)]"
                            : "bg-night/70 border-white/10 text-zinc-300 hover:border-white/25"
                        }`}
                      >
                        <Icon className={`h-4 w-4 mb-1.5 ${selected ? "text-orange-400" : "text-zinc-500"}`} />
                        <p className="text-xs font-semibold">{opt.label}</p>
                        <p className="text-[11px] text-zinc-400">{opt.desc}</p>
                      </button>
                    );
                  })}
                </div>
                <select
                  aria-label="Diet Preference"
                  value={diet}
                  onChange={(e) => setDiet(e.target.value as typeof diet)}
                  className="sr-only"
                >
                  <option value="veg">Vegetarian</option>
                  <option value="jain">Jain</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="nonveg">Non-Vegetarian</option>
                </select>
              </div>

              {/* Allergen Quick-Toggles + Text Input */}
              <div className="space-y-2.5">
                <label className="block text-xs font-medium text-zinc-400">
                  Declared Allergens (comma-separated or tap chips)
                </label>
                <div className="flex flex-wrap gap-2">
                  {COMMON_ALLERGENS.map((item) => {
                    const active = activeAllergenSet.has(item);
                    return (
                      <button
                        key={item}
                        type="button"
                        onClick={() => toggleAllergen(item)}
                        aria-pressed={active}
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs border transition-colors ${
                          active
                            ? "bg-red-500/15 border-red-400/45 text-red-200 font-medium"
                            : "bg-night/70 border-white/10 text-zinc-400 hover:text-zinc-200 hover:border-white/25"
                        }`}
                      >
                        {active && <Check className="h-3 w-3" />}
                        {item.replace(/_/g, " ")}
                      </button>
                    );
                  })}
                </div>
                <input
                  value={allergens}
                  onChange={(e) => setAllergens(e.target.value)}
                  placeholder="peanut, dairy, gluten"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-white focus:border-orange-500 focus:outline-none"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium text-zinc-400 mb-1.5">Default Budget (₹)</label>
                  <input
                    type="number"
                    min={0}
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-white focus:border-orange-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium text-zinc-400 mb-1.5">City</label>
                  <input
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Bengaluru"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-white focus:border-orange-500 focus:outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium text-zinc-400 mb-1.5">Delivery Address</label>
                <input
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="MG Road, Bengaluru"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-night border border-white/10 text-white focus:border-orange-500 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/10">
                <button
                  type="submit"
                  disabled={saving}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-night font-semibold transition-colors shadow-[0_8px_20px_-8px_rgba(255,178,36,0.55)]"
                >
                  <Save className="h-4 w-4" />
                  {saving ? "Saving..." : "Save Profile"}
                </button>
                {statusMsg && (
                  <span className="text-xs px-3 py-1 rounded-full bg-emerald-500/12 border border-emerald-400/30 text-emerald-200">
                    {statusMsg}
                  </span>
                )}
              </div>
            </div>

            <div className="p-4 rounded-2xl bg-emerald-500/[0.07] border border-emerald-400/20 flex items-start gap-3 text-xs text-emerald-100/90">
              <ShieldCheck className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
              <p className="leading-relaxed">
                Your dietary and allergen preferences are strictly enforced server-side by the
                Twiggy Genie ordering engine on every cart, preview, and order operation.
              </p>
            </div>
          </form>
        )}
      </main>
    </div>
  );
}
