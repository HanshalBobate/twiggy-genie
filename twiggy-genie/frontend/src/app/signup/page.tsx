"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { CheckCircle2, Leaf, Loader2, ShieldCheck } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [city, setCity] = useState("Bengaluru");
  const [allergensText, setAllergensText] = useState("");
  const [budget, setBudget] = useState("500");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const allergens = allergensText
        .split(",")
        .map((a) => a.trim().toLowerCase())
        .filter(Boolean);

      const res = await fetch("/api/auth/signup", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: fullName || null,
          email,
          password,
          diet,
          city: city || null,
          allergens,
          budget: budget ? Number(budget) : null,
        }),
      });
      const data = await res.json();
      if (!res.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Could not create account");
        return;
      }
      router.push("/chat");
      router.refresh();
    } catch {
      setError("Network error. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-dvh grid lg:grid-cols-[1fr_1.08fr] bg-genie-ambient">
      {/* Visual Brand Panel (desktop) */}
      <aside className="hidden lg:flex relative overflow-hidden border-r border-white/10 p-10 flex-col justify-between">
        <img
          src="/images/cuisine-north-indian.jpg"
          alt="Paneer tikka masala and butter naan"
          className="absolute inset-0 w-full h-full object-cover opacity-35"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-night via-night/80 to-night/55" aria-hidden="true" />
        <Link href="/" className="relative z-10 w-fit">
          <BrandLogo size="lg" showTagline />
        </Link>
        <div className="relative z-10 space-y-5 max-w-md">
          <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-400/30 text-xs text-emerald-200">
            <Leaf className="h-3.5 w-3.5" />
            Server-enforced personal preferences
          </span>
          <h2 className="text-3xl font-bold text-white leading-tight">
            Set your food rules once. Genie remembers them.
          </h2>
          <ul className="space-y-2.5 text-sm text-zinc-300">
            <li className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              Strict Veg, Jain, Eggetarian &amp; Non-veg filtering
            </li>
            <li className="flex items-center gap-2.5">
              <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              Fail-closed allergen safety across every dish
            </li>
            <li className="flex items-center gap-2.5">
              <ShieldCheck className="h-4 w-4 text-orange-400 shrink-0" />
              Default budget enforced on every cart &amp; preview
            </li>
          </ul>
        </div>
      </aside>

      {/* Form Panel */}
      <main className="flex items-center justify-center px-4 py-8">
        <div className="w-full max-w-md p-6 sm:p-8 rounded-2xl card-elevated animate-fade-up">
          <div className="lg:hidden mb-6">
            <Link href="/">
              <BrandLogo size="md" showTagline />
            </Link>
          </div>
          <div className="mb-6">
            <h1 className="text-2xl font-bold text-white">Create your account</h1>
            <p className="text-sm text-zinc-400 mt-1">Set your food rules for Genie</p>
          </div>

          {error && (
            <div role="alert" className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/25 text-sm text-red-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="fullName" className="block text-sm font-medium text-zinc-300 mb-1">
                Full Name
              </label>
              <input
                id="fullName"
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500 transition-colors"
                placeholder="Aarav Sharma"
              />
            </div>

            <div>
              <label htmlFor="email" className="block text-sm font-medium text-zinc-300 mb-1">
                Email
              </label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500 transition-colors"
                placeholder="you@example.com"
              />
            </div>

            <div>
              <label htmlFor="password" className="block text-sm font-medium text-zinc-300 mb-1">
                Password (min 8 chars)
              </label>
              <input
                id="password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500 transition-colors"
                placeholder="••••••••"
              />
            </div>

            <div className="pt-2 border-t border-white/10">
              <p className="text-xs font-medium uppercase tracking-wider text-orange-300/90 mb-3">
                Food Guardrails
              </p>
              <div className="grid grid-cols-1 min-[400px]:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="diet" className="block text-sm font-medium text-zinc-300 mb-1">
                    Diet
                  </label>
                  <select
                    id="diet"
                    value={diet}
                    onChange={(e) => setDiet(e.target.value as typeof diet)}
                    className="w-full px-3 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500"
                  >
                    <option value="veg">Veg</option>
                    <option value="jain">Jain</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="nonveg">Non-veg</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="city" className="block text-sm font-medium text-zinc-300 mb-1">
                    City
                  </label>
                  <input
                    id="city"
                    type="text"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500"
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 min-[400px]:grid-cols-2 gap-3 mt-3">
                <div>
                  <label htmlFor="allergens" className="block text-sm font-medium text-zinc-300 mb-1">
                    Allergens (comma-sep)
                  </label>
                  <input
                    id="allergens"
                    type="text"
                    value={allergensText}
                    onChange={(e) => setAllergensText(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500"
                    placeholder="peanuts, dairy"
                  />
                </div>
                <div>
                  <label htmlFor="budget" className="block text-sm font-medium text-zinc-300 mb-1">
                    Default Budget (₹)
                  </label>
                  <input
                    id="budget"
                    type="number"
                    min={0}
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-night border border-white/10 text-white focus:outline-none focus:border-orange-500"
                  />
                </div>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-50 text-night font-semibold flex items-center justify-center gap-2 transition-colors shadow-[0_8px_24px_-8px_rgba(255,178,36,0.55)]"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Create account
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-zinc-400">
            Already have an account?{" "}
            <Link href="/login" className="text-orange-400 hover:text-orange-300 font-medium">
              Log in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
