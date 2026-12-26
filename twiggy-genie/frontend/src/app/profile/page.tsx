"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Save, ShieldCheck, User as UserIcon } from "lucide-react";
import type { User } from "@/lib/types";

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
    <div className="min-h-screen bg-[#0b0c10] text-zinc-100 px-4 py-8 max-w-2xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <Link
          href="/chat"
          className="p-2 rounded-xl bg-[#13151b] border border-white/10 text-zinc-300 hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="text-2xl font-semibold text-white">Profile &amp; Preferences</h1>
      </div>

      {!user ? (
        <p className="text-sm text-zinc-400">Loading profile...</p>
      ) : (
        <form onSubmit={handleSave} className="space-y-4">
          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 flex items-center gap-4">
            <div className="h-12 w-12 rounded-2xl bg-orange-500/15 border border-orange-500/30 flex items-center justify-center text-orange-400">
              <UserIcon className="h-6 w-6" />
            </div>
            <div>
              <p className="font-semibold text-white">{user.full_name || "Twiggy User"}</p>
              <p className="text-sm text-zinc-400">{user.email}</p>
            </div>
          </div>

          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 space-y-4 text-sm">
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Full Name</label>
              <input
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Diet Preference</label>
                <select
                  value={diet}
                  onChange={(e) => setDiet(e.target.value as typeof diet)}
                  className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
                >
                  <option value="veg">Vegetarian</option>
                  <option value="jain">Jain</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="nonveg">Non-Vegetarian</option>
                </select>
              </div>
              <div>
                <label className="block text-xs text-zinc-400 mb-1">Default Budget (₹)</label>
                <input
                  type="number"
                  min={0}
                  value={budget}
                  onChange={(e) => setBudget(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Declared Allergens (comma-separated)</label>
              <input
                value={allergens}
                onChange={(e) => setAllergens(e.target.value)}
                placeholder="peanut, dairy, gluten"
                className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">City</label>
              <input
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="Bengaluru"
                className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
              />
            </div>
            <div>
              <label className="block text-xs text-zinc-400 mb-1">Delivery Address</label>
              <input
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="MG Road, Bengaluru"
                className="w-full px-3 py-2 rounded-xl bg-[#0b0c10] border border-white/10 text-white"
              />
            </div>

            <div className="flex items-center justify-between pt-2">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-white font-medium"
              >
                <Save className="h-4 w-4" />
                {saving ? "Saving..." : "Save Profile"}
              </button>
              {statusMsg && <span className="text-xs text-orange-300">{statusMsg}</span>}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-orange-500/10 border border-orange-500/20 flex items-start gap-3 text-xs text-orange-200">
            <ShieldCheck className="h-4 w-4 text-orange-400 shrink-0 mt-0.5" />
            <p>
              Your dietary and allergen preferences are strictly enforced server-side by the
              Twiggy Genie ordering system on every cart and order operation.
            </p>
          </div>
        </form>
      )}
    </div>
  );
}
