"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

function useIsLoggedIn(): { loggedIn: boolean; checked: boolean } {
  const [state, setState] = useState({ loggedIn: false, checked: false });
  useEffect(() => {
    let active = true;
    fetch("/api/proxy/auth/me", { cache: "no-store" })
      .then((r) => {
        if (active) setState({ loggedIn: r.ok, checked: true });
      })
      .catch(() => {
        if (active) setState({ loggedIn: false, checked: true });
      });
    return () => {
      active = false;
    };
  }, []);
  return state;
}

export function HideWhenLoggedIn({ children }: { children: React.ReactNode }) {
  const { loggedIn, checked } = useIsLoggedIn();
  if (!checked || loggedIn) return null;
  return <>{children}</>;
}

export function HomeSecondaryCta({
  loggedOutLabel = "Create account",
  loggedInLabel = "View orders",
}: {
  loggedOutLabel?: string;
  loggedInLabel?: string;
}) {
  const { loggedIn, checked } = useIsLoggedIn();
  if (!checked) return null;
  if (loggedIn) {
    return (
      <Link
        href="/orders"
        className="inline-flex items-center justify-center px-6 py-3.5 rounded-xl border border-white/15 bg-white/[0.03] hover:bg-white/[0.07] font-medium transition-colors"
      >
        {loggedInLabel}
      </Link>
    );
  }
  return (
    <Link
      href="/signup"
      className="inline-flex items-center justify-center px-6 py-3.5 rounded-xl border border-white/15 bg-white/[0.03] hover:bg-white/[0.07] font-medium transition-colors"
    >
      {loggedOutLabel}
    </Link>
  );
}
