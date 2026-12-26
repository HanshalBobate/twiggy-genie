"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ShieldCheck, User as UserIcon } from "lucide-react";
import type { User } from "@/lib/types";

export default function ProfilePage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    async function load() {
      const res = await fetch("/api/proxy/auth/me");
      if (res.status === 401) {
        router.push("/login");
        return;
      }
      if (res.ok) {
        setUser(await res.json());
      }
    }
    load();
  }, [router]);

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
        <div className="space-y-4">
          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 flex items-center gap-4">
            <div className="h-12 w-12 rounded-2xl bg-orange-500/15 border border-orange-500/30 flex items-center justify-center text-orange-400">
              <UserIcon className="h-6 w-6" />
            </div>
            <div>
              <p className="font-semibold text-white">{user.full_name || "Twiggy User"}</p>
              <p className="text-sm text-zinc-400">{user.email}</p>
            </div>
          </div>

          <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 space-y-3 text-sm">
            <div className="flex justify-between">
              <span className="text-zinc-400">Diet Preference</span>
              <span className="font-medium text-white uppercase">
                {user.profile?.diet || "Not set"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Declared Allergens</span>
              <span className="font-medium text-white">
                {user.profile?.allergens?.length
                  ? user.profile.allergens.join(", ")
                  : "None"}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">City</span>
              <span className="font-medium text-white">{user.profile?.city || "Not set"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-zinc-400">Default Budget</span>
              <span className="font-medium text-white">
                {user.profile?.budget_paise != null
                  ? `₹${(user.profile.budget_paise / 100).toFixed(2)}`
                  : "Not set"}
              </span>
            </div>
          </div>

          <div className="p-4 rounded-xl bg-orange-500/10 border border-orange-500/20 flex items-start gap-3 text-xs text-orange-200">
            <ShieldCheck className="h-4 w-4 text-orange-400 shrink-0 mt-0.5" />
            <p>
              Your dietary and allergen preferences are strictly enforced server-side by the
              Twiggy Genie ordering system on every cart and order operation.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
