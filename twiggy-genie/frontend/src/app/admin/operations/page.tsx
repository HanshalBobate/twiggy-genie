"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Boxes, RefreshCw, ShieldAlert, Truck } from "lucide-react";

interface OpsOverview {
  active_orders: number;
  orders_by_status: Record<string, number>;
  restaurants_open: number;
  restaurants_closed: number;
  low_stock_dishes: number;
  unavailable_dishes: number;
  total_reserved_units: number;
  delivery_partners_total: number;
  delivery_partners_available: number;
  is_simulated: boolean;
}

export default function AdminOperationsPage() {
  const router = useRouter();
  const [data, setData] = useState<OpsOverview | null>(null);
  const [authError, setAuthError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setAuthError(null);
    try {
      const res = await fetch("/api/proxy/admin/operations/overview");
      if (res.status === 401) {
        router.push("/login");
        return;
      }
      if (res.status === 403) {
        setAuthError("Administrator access required to view Operations Console.");
        return;
      }
      if (res.ok) {
        setData(await res.json());
      }
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    load();
  }, [load]);

  async function seedInventory() {
    const res = await fetch("/api/proxy/admin/operations/inventory/seed?default_qty=20", {
      method: "POST",
    });
    if (res.ok) {
      const d = await res.json();
      setMessage(`Seeded ${d.seeded_rows} simulated inventory row(s).`);
      await load();
    }
  }

  async function seedPartners() {
    const res = await fetch("/api/proxy/admin/operations/partners/seed?count=8", {
      method: "POST",
    });
    if (res.ok) {
      const d = await res.json();
      setMessage(`Seeded ${d.seeded_partners} simulated delivery partner(s).`);
      await load();
    }
  }

  return (
    <div className="min-h-screen bg-[#0b0c10] text-zinc-100 px-4 sm:px-6 py-6 max-w-6xl mx-auto space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link
            href="/chat"
            className="p-2 rounded-xl bg-[#13151b] border border-white/10 text-zinc-300 hover:text-white"
            aria-label="Back to chat"
          >
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h1 className="text-xl sm:text-2xl font-semibold text-white">
              Operations Console
            </h1>
            <p className="text-xs text-amber-300">
              Simulated inventory &amp; delivery partner controls (not live GPS/stock)
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-xs font-medium text-white"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </header>

      {authError ? (
        <div className="p-8 rounded-2xl bg-[#13151b] border border-red-500/30 text-center space-y-2">
          <ShieldAlert className="h-8 w-8 text-red-400 mx-auto" />
          <p className="text-sm text-red-200">{authError}</p>
        </div>
      ) : (
        <>
          {message && (
            <div className="p-3 rounded-xl bg-orange-500/10 border border-orange-500/30 text-xs text-orange-200">
              {message}
            </div>
          )}

          <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
            {[
              ["Active Orders", data?.active_orders ?? "—"],
              ["Open / Closed", data ? `${data.restaurants_open} / ${data.restaurants_closed}` : "—"],
              ["Low / Out of Stock", data ? `${data.low_stock_dishes} / ${data.unavailable_dishes}` : "—"],
              ["Reserved Units", data?.total_reserved_units ?? "—"],
              [
                "Riders (Avail / Total)",
                data ? `${data.delivery_partners_available} / ${data.delivery_partners_total}` : "—",
              ],
            ].map(([label, val]) => (
              <div key={String(label)} className="p-4 rounded-2xl bg-[#13151b] border border-white/10">
                <p className="text-xs text-zinc-400">{label}</p>
                <p className="text-lg font-semibold text-white mt-1">{val}</p>
              </div>
            ))}
          </section>

          <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 space-y-3">
              <h2 className="text-sm font-semibold text-white">Orders by Status</h2>
              {data && Object.keys(data.orders_by_status).length > 0 ? (
                <div className="space-y-1.5 text-xs">
                  {Object.entries(data.orders_by_status).map(([st, cnt]) => (
                    <div key={st} className="flex justify-between py-1 border-b border-white/5">
                      <span className="font-mono text-orange-300">{st}</span>
                      <span className="font-semibold text-white">{cnt}</span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-zinc-500">No orders yet.</p>
              )}
            </div>

            <div className="p-5 rounded-2xl bg-[#13151b] border border-white/10 space-y-3">
              <h2 className="text-sm font-semibold text-white">Simulation Setup</h2>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={seedInventory}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-white"
                >
                  <Boxes className="h-4 w-4 text-orange-400" />
                  Seed Simulated Inventory
                </button>
                <button
                  type="button"
                  onClick={seedPartners}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-white"
                >
                  <Truck className="h-4 w-4 text-orange-400" />
                  Seed Delivery Partners
                </button>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
