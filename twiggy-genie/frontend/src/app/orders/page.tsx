"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ChevronRight, IndianRupee, Package, ShoppingBag, Truck } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { EmptyOrdersIllustration } from "@/components/FoodVisuals";
import { HorizontalBarList } from "@/components/MiniBarChart";
import type { Order } from "@/lib/types";

function statusBadgeClass(status: string): string {
  const s = status.toUpperCase();
  if (s === "DELIVERED") return "bg-emerald-500/15 border-emerald-400/35 text-emerald-300";
  if (s === "CANCELLED" || s === "REJECTED" || s === "DELIVERY_FAILED")
    return "bg-red-500/15 border-red-400/35 text-red-300";
  return "bg-orange-500/15 border-orange-400/35 text-orange-300";
}

export default function OrdersPage() {
  const router = useRouter();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    async function load() {
      const res = await fetch("/api/proxy/orders");
      if (res.status === 401) {
        router.push("/login");
        return;
      }
      if (res.ok) {
        setOrders(await res.json());
      } else {
        setFailed(true);
      }
      setLoading(false);
    }
    load().catch(() => {
      setFailed(true);
      setLoading(false);
    });
  }, [router]);

  const summary = useMemo(() => {
    const activeStatuses = new Set(["PLACED", "ACCEPTED", "PREPARING", "READY_FOR_PICKUP", "OUT_FOR_DELIVERY"]);
    let totalSpentPaise = 0;
    let activeCount = 0;
    const byStatus: Record<string, number> = {};
    for (const o of orders) {
      const s = o.status.toUpperCase();
      byStatus[s] = (byStatus[s] || 0) + 1;
      if (activeStatuses.has(s)) activeCount += 1;
      if (s !== "CANCELLED" && s !== "REJECTED") {
        totalSpentPaise += o.total_paise;
      }
    }
    return {
      total: orders.length,
      activeCount,
      deliveredCount: byStatus["DELIVERED"] || 0,
      totalSpent: totalSpentPaise / 100,
      statusBars: Object.entries(byStatus).map(([label, value]) => ({
        label: label.replace(/_/g, " "),
        value,
        colorClass:
          label === "DELIVERED"
            ? "bg-gradient-to-r from-emerald-500 to-emerald-300"
            : label === "CANCELLED" || label === "REJECTED"
            ? "bg-gradient-to-r from-red-500 to-rose-400"
            : "bg-gradient-to-r from-orange-500 to-amber-300",
      })),
    };
  }, [orders]);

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
            <h1 className="text-lg sm:text-xl font-bold text-white truncate">Order History</h1>
          </div>
          <Link href="/" className="hidden sm:block shrink-0">
            <BrandLogo size="sm" />
          </Link>
        </div>
      </header>

      <main className="px-4 sm:px-6 py-8 max-w-5xl mx-auto space-y-6">
        {loading ? (
          <div role="status" aria-label="Loading orders" className="space-y-3">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {[0, 1, 2, 3].map((i) => <div key={i} className="h-24 rounded-2xl bg-surface animate-pulse" />)}
            </div>
            {[0, 1, 2].map((i) => <div key={i} className="h-20 rounded-2xl bg-surface animate-pulse" />)}
          </div>
        ) : failed ? (
          <div className="p-6 rounded-2xl card-elevated border border-red-500/30">
            <p role="alert" className="text-red-300">Orders could not be loaded. Refresh to try again.</p>
          </div>
        ) : orders.length === 0 ? (
          <div className="p-10 sm:p-14 rounded-3xl card-elevated text-center space-y-4">
            <EmptyOrdersIllustration className="h-28 w-28 mx-auto" />
            <div>
              <p className="text-lg font-semibold text-white">No orders yet</p>
              <p className="text-sm text-zinc-400 mt-1 max-w-sm mx-auto">
                Start a chat with Genie to discover meals, build your cart, and place your first order.
              </p>
            </div>
            <Link
              href="/chat"
              className="inline-flex items-center gap-2 mt-2 px-5 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold transition-colors"
            >
              Order with Genie
            </Link>
          </div>
        ) : (
          <>
            {/* Customer Dashboard Summary (computed from real orders) */}
            <section className="grid grid-cols-2 lg:grid-cols-4 gap-3 animate-fade-up">
              {[
                { label: "Total Orders", value: String(summary.total), icon: Package, color: "text-orange-300" },
                { label: "Active Now", value: String(summary.activeCount), icon: Truck, color: "text-amber-300" },
                { label: "Delivered", value: String(summary.deliveredCount), icon: ShoppingBag, color: "text-emerald-300" },
                { label: "Total Spent", value: `₹${summary.totalSpent.toFixed(0)}`, icon: IndianRupee, color: "text-orange-200" },
              ].map((kpi) => {
                const Icon = kpi.icon;
                return (
                  <div key={kpi.label} className="p-4 rounded-2xl card-elevated flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs text-zinc-400">{kpi.label}</p>
                      <p className="text-2xl font-bold text-white mt-1 truncate">{kpi.value}</p>
                    </div>
                    <span className={`h-8 w-8 rounded-lg bg-white/5 border border-white/10 flex items-center justify-center shrink-0 ${kpi.color}`}>
                      <Icon className="h-4 w-4" />
                    </span>
                  </div>
                );
              })}
            </section>

            {/* Status Distribution + Recent Orders */}
            <section className="grid grid-cols-1 lg:grid-cols-[1fr_2.2fr] gap-5 items-start">
              <div className="p-5 rounded-2xl card-elevated space-y-3">
                <h2 className="text-sm font-semibold text-white">Order Breakdown</h2>
                <HorizontalBarList items={summary.statusBars} />
                <div className="pt-3 border-t border-white/10 flex flex-wrap gap-2">
                  <Link href="/chat" className="text-xs px-3 py-1.5 rounded-lg bg-orange-500/15 border border-orange-400/30 text-orange-200 hover:bg-orange-500/25 transition-colors">
                    New order
                  </Link>
                  <Link href="/profile" className="text-xs px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-zinc-300 hover:bg-white/10 transition-colors">
                    Edit preferences
                  </Link>
                </div>
              </div>

              <div className="space-y-3">
                {orders.map((order) => {
                  const itemCount = order.items?.reduce((s, it) => s + it.quantity, 0) || 0;
                  return (
                    <Link
                      key={order.id}
                      href={`/orders/${order.id}`}
                      className="group block p-4 sm:p-5 rounded-2xl card-elevated card-interactive"
                    >
                      <div className="flex items-center justify-between gap-4">
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="font-semibold text-white group-hover:text-orange-200 transition-colors">
                              Order #{order.id}
                            </p>
                            <span className={`inline-block px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${statusBadgeClass(order.status)}`}>
                              {order.status.replace(/_/g, " ")}
                            </span>
                          </div>
                          <p className="text-xs text-zinc-400 mt-1">
                            {order.restaurant_id || "Restaurant"}
                            {itemCount > 0 ? ` · ${itemCount} item${itemCount === 1 ? "" : "s"}` : ""} ·{" "}
                            {new Date(order.created_at).toLocaleString()}
                          </p>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <p className="text-base font-bold text-white font-mono">
                            ₹{(order.total_paise / 100).toFixed(2)}
                          </p>
                          <ChevronRight className="h-4 w-4 text-zinc-500 group-hover:text-orange-400 transition-colors" />
                        </div>
                      </div>
                    </Link>
                  );
                })}
              </div>
            </section>
          </>
        )}
      </main>
    </div>
  );
}
