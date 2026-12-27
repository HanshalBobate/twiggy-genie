"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, CheckCircle2, Clock, MapPin, Receipt, UtensilsCrossed } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { OrderLifecycleStepper } from "@/components/OrderLifecycleStepper";
import type { OrderTrack } from "@/lib/types";

export default function OrderDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const router = useRouter();
  const [data, setData] = useState<OrderTrack | null>(null);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);

  const load = useCallback(async () => {
    const res = await fetch(`/api/proxy/orders/${id}/track`);
    if (res.status === 401) {
      router.push("/login");
      return;
    }
    if (res.ok) {
      setData(await res.json());
    }
    setLoading(false);
  }, [id, router]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, [load]);

  async function handleCancel() {
    if (cancelling) return;
    setCancelling(true);
    setCancelError(null);
    try {
      const res = await fetch(`/api/proxy/orders/${id}/cancel`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ reason: "Cancelled by user" }),
      });
      if (res.ok) {
        await load();
      } else {
        const err = await res.json().catch(() => ({}));
        setCancelError(
          typeof err.detail === "string"
            ? err.detail
            : "Could not cancel this order. Please refresh and try again."
        );
      }
    } catch {
      setCancelError("Network error while cancelling order. Please check status before retrying.");
    } finally {
      setCancelling(false);
    }
  }

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              href="/orders"
              aria-label="Back to orders"
              className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white transition-colors"
            >
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <h1 className="text-lg sm:text-xl font-bold text-white truncate">Order #{id}</h1>
          </div>
          <Link href="/" className="hidden sm:block shrink-0">
            <BrandLogo size="sm" />
          </Link>
        </div>
      </header>

      <main className="px-4 sm:px-6 py-8 max-w-4xl mx-auto">
        {!loading && !data ? (
          <div className="p-6 rounded-2xl card-elevated border border-red-500/30">
            <p role="alert" className="text-red-300">This order could not be loaded. Refresh to try again.</p>
          </div>
        ) : !data ? (
          <div className="space-y-4">
            <div className="h-40 rounded-2xl bg-surface animate-pulse" />
            <div className="h-52 rounded-2xl bg-surface animate-pulse" />
          </div>
        ) : (
          <div className="space-y-5 animate-fade-up">
            {/* Status Hero Card + Visual Lifecycle Stepper */}
            <div className="p-5 sm:p-6 rounded-2xl card-elevated space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div className="space-y-1">
                  <p className="text-xs uppercase tracking-wider text-zinc-400">Current Status</p>
                  <p className="text-2xl font-bold text-orange-400">
                    {data.order.status.replace(/_/g, " ")}
                  </p>
                  {data.restaurant && (
                    <p className="text-sm text-zinc-200 flex items-center gap-1.5 pt-1">
                      <UtensilsCrossed className="h-3.5 w-3.5 text-orange-300" />
                      {data.restaurant.name}
                      <span className="text-zinc-500">·</span>
                      <span className="text-zinc-400 inline-flex items-center gap-1">
                        <MapPin className="h-3.5 w-3.5" />
                        {data.restaurant.city}
                      </span>
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2.5">
                  {data.order.estimated_delivery_minutes !== null && (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-orange-500/12 border border-orange-400/25 text-xs font-medium text-orange-200">
                      <Clock className="h-3.5 w-3.5" />
                      Est. {data.order.estimated_delivery_minutes} mins (simulated)
                    </span>
                  )}
                  {["PLACED", "ACCEPTED", "PREPARING"].includes(data.order.status) && (
                    <button
                      type="button"
                      disabled={cancelling}
                      onClick={handleCancel}
                      className="px-4 py-2 rounded-xl bg-red-500/15 hover:bg-red-500/25 border border-red-500/35 text-red-300 text-sm font-medium disabled:opacity-50 transition-colors"
                    >
                      {cancelling ? "Cancelling..." : "Cancel Order"}
                    </button>
                  )}
                </div>
              </div>

              <OrderLifecycleStepper status={data.order.status} />
            </div>

            {cancelError && (
              <div
                role="alert"
                className="p-3.5 rounded-xl bg-red-500/10 border border-red-500/30 text-sm text-red-300"
              >
                {cancelError}
              </div>
            )}

            <div className="grid grid-cols-1 md:grid-cols-[1.35fr_1fr] gap-5 items-start">
              {/* Connected Vertical Status Timeline */}
              <div className="p-5 sm:p-6 rounded-2xl card-elevated space-y-4">
                <div>
                  <h2 className="font-semibold text-white">Status Timeline</h2>
                  <p className="text-xs text-zinc-500 mt-0.5">
                    Simulated order lifecycle &amp; rider progress (polled every 10s; not live GPS).
                  </p>
                </div>
                <ol className="relative border-l-2 border-white/10 ml-2.5 space-y-5 pl-5">
                  {data.status_history.map((h, i) => (
                    <li key={i} className="relative text-sm">
                      <span
                        className="absolute -left-[29px] top-0.5 h-5 w-5 rounded-full bg-surface border border-orange-400/50 flex items-center justify-center text-orange-400"
                        aria-hidden="true"
                      >
                        <CheckCircle2 className="h-3 w-3" />
                      </span>
                      <p className="font-semibold text-white">{h.status.replace(/_/g, " ")}</p>
                      {h.note && <p className="text-xs text-zinc-400 mt-0.5">{h.note}</p>}
                      <p className="text-[11px] text-zinc-500 flex items-center gap-1 mt-1">
                        <Clock className="h-3 w-3" />
                        {new Date(h.created_at).toLocaleString()}
                      </p>
                    </li>
                  ))}
                </ol>
              </div>

              {/* Receipt-style Items Summary */}
              <div className="p-5 sm:p-6 rounded-2xl card-elevated space-y-4">
                <h2 className="font-semibold text-white flex items-center gap-2">
                  <Receipt className="h-4 w-4 text-orange-400" />
                  Order Summary
                </h2>
                <div className="space-y-2.5">
                  {data.order.items.map((item) => (
                    <div key={item.id} className="flex justify-between gap-3 text-sm text-zinc-300">
                      <span>
                        <span className="text-orange-300 font-semibold">{item.quantity}×</span>{" "}
                        {item.dish_name}
                      </span>
                      <span className="font-mono shrink-0">
                        ₹{((item.unit_price_paise * item.quantity) / 100).toFixed(2)}
                      </span>
                    </div>
                  ))}
                </div>
                <div className="border-t border-dashed border-white/15 pt-3 space-y-1.5 text-xs">
                  <div className="flex justify-between text-zinc-400">
                    <span>Subtotal</span>
                    <span className="font-mono">₹{(data.order.subtotal_paise / 100).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-zinc-400">
                    <span>Delivery fee</span>
                    <span className="font-mono">₹{(data.order.delivery_fee_paise / 100).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between text-base font-bold text-white pt-2">
                    <span>Total</span>
                    <span className="font-mono text-orange-300">
                      ₹{(data.order.total_paise / 100).toFixed(2)}
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
