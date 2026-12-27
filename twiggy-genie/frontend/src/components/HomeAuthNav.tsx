"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { LogOut, Utensils } from "lucide-react";

interface MeUser {
  id: number;
  full_name?: string | null;
  email: string;
}

export function HomeAuthNav({ mobile = false }: { mobile?: boolean }) {
  const [user, setUser] = useState<MeUser | null>(null);
  const [checked, setChecked] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await fetch("/api/auth/logout", { method: "POST" });
      setUser(null);
      window.location.href = "/";
    } finally {
      setLoggingOut(false);
    }
  }

  useEffect(() => {
    let active = true;
    fetch("/api/proxy/auth/me", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active) return;
        if (data && data.id) setUser(data);
      })
      .catch(() => {})
      .finally(() => {
        if (active) setChecked(true);
      });
    return () => {
      active = false;
    };
  }, []);

  if (!checked) {
    return mobile ? (
      <div className="pt-2 border-t border-white/10 h-12" />
    ) : (
      <div className="hidden sm:flex items-center gap-2.5 text-sm min-w-[172px] justify-end">
        <span className="h-9 w-20 rounded-lg bg-white/5 animate-pulse" />
      </div>
    );
  }

  if (user) {
    const displayName = (user.full_name || user.email.split("@")[0] || "Foodie").trim();
    const firstName = displayName.split(/\s+/)[0];
    const initial = displayName.charAt(0).toUpperCase() || "F";

    if (mobile) {
      return (
        <div className="pt-2 border-t border-white/10 flex flex-col gap-2">
          <Link
            href="/profile"
            className="py-2.5 px-3 rounded-xl bg-white/5 border border-orange-400/25 flex items-center gap-3"
          >
            <span className="relative h-9 w-9 rounded-full bg-gradient-to-br from-orange-300 via-orange-500 to-amber-600 text-night font-bold flex items-center justify-center shadow-md shrink-0">
              {initial}
              <span className="absolute -bottom-0.5 -right-0.5 h-4 w-4 rounded-full bg-night border border-orange-400/60 flex items-center justify-center text-orange-300">
                <Utensils className="h-2.5 w-2.5" />
              </span>
            </span>
            <span className="min-w-0">
              <span className="block text-sm font-semibold text-white truncate">{displayName}</span>
              <span className="block text-[11px] text-orange-300">View Foodie Profile</span>
            </span>
          </Link>
          <Link
            href="/chat"
            className="py-3 text-center rounded-lg bg-orange-500 text-night font-semibold"
          >
            Open Genie Chat
          </Link>
          <button
            type="button"
            onClick={handleLogout}
            disabled={loggingOut}
            className="py-2.5 text-center rounded-lg border border-red-500/30 bg-red-500/10 text-red-300 text-sm font-medium inline-flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <LogOut className="h-4 w-4" />
            {loggingOut ? "Logging out..." : "Log out"}
          </button>
        </div>
      );
    }

    return (
      <div className="hidden sm:flex items-center gap-2.5 text-sm">
        <Link
          href="/chat"
          className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-night font-semibold transition-colors shadow-[0_6px_20px_-6px_rgba(255,178,36,0.6)]"
        >
          Open Genie
        </Link>
        <Link
          href="/profile"
          title={`Signed in as ${displayName}`}
          className="inline-flex items-center gap-2 pl-1 pr-3 py-1 rounded-full bg-surface/90 border border-orange-400/35 hover:border-orange-300 transition-colors"
        >
          <span className="relative h-8 w-8 rounded-full bg-gradient-to-br from-orange-300 via-orange-500 to-amber-600 text-night text-xs font-extrabold flex items-center justify-center shadow-sm">
            {initial}
            <span
              className="absolute -bottom-0.5 -right-0.5 h-3.5 w-3.5 rounded-full bg-night border border-orange-400/70 flex items-center justify-center text-orange-300"
              aria-hidden="true"
            >
              <Utensils className="h-2 w-2" />
            </span>
          </span>
          <span className="font-medium text-zinc-100 max-w-[110px] truncate">
            {firstName}
          </span>
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          disabled={loggingOut}
          aria-label="Log out"
          title="Log out"
          className="p-2 rounded-lg border border-white/10 bg-surface/80 text-zinc-400 hover:text-red-300 hover:border-red-500/35 hover:bg-red-500/10 disabled:opacity-50 transition-colors"
        >
          <LogOut className="h-4 w-4" />
        </button>
      </div>
    );
  }

  if (mobile) {
    return (
      <div className="pt-2 border-t border-white/10 flex flex-col gap-2">
        <Link href="/login" className="py-3 text-center rounded-lg border border-white/15">
          Log in
        </Link>
        <Link href="/signup" className="py-3 text-center rounded-lg bg-orange-500 text-night font-semibold">
          Get started
        </Link>
      </div>
    );
  }

  return (
    <div className="hidden sm:flex items-center gap-2.5 text-sm">
      <Link href="/login" className="px-4 py-2 rounded-lg text-zinc-200 hover:text-white hover:bg-white/5 transition-colors">
        Log in
      </Link>
      <Link href="/signup" className="px-4 py-2 rounded-lg bg-orange-500 hover:bg-orange-600 text-night font-semibold transition-colors shadow-[0_6px_20px_-6px_rgba(255,178,36,0.6)]">
        Get started
      </Link>
    </div>
  );
}
