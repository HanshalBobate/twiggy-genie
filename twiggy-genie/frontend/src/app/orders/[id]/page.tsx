"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, CheckCircle2, Clock } from "lucide-react";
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
    <div className="min-h-dvh bg-night text-zinc-100 px-4 py-8 max-w-3xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <Link
          href="/orders"
          className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="text-2xl font-semibold text-white">Order #{id}</h1>
      </div>

      {!loading && !data ? (
        <p role="alert" className="text-red-300">This order could not be loaded. Refresh to try again.</p>
      ) : !data ? (
        <p className="text-sm text-zinc-400">Loading order tracking...</p>
      ) : (
        <div className="space-y-6">
          <div className="p-5 rounded-2xl bg-surface border border-white/10 flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-xs text-zinc-400">Current Status</p>
              <p className="text-lg font-semibold text-orange-400">{data.order.status}</p>
              {data.restaurant && (
                <p className="text-sm text-zinc-300 mt-1">
                  {data.restaurant.name} ({data.restaurant.city})
                </p>
              )}
            </div>
            {["PLACED", "ACCEPTED", "PREPARING"].includes(data.order.status) && (
              <button
                type="button"
                disabled={cancelling}
                onClick={handleCancel}
                className="px-4 py-2 rounded-xl bg-red-500/15 hover:bg-red-500/25 border border-red-500/30 text-red-300 text-sm font-medium disabled:opacity-50"
              >
                {cancelling ? "Cancelling..." : "Cancel Order"}
              </button>
            )}
          </div>

          {cancelError && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-sm text-red-300"
            >
              {cancelError}
            </div>
          )}

          <div className="p-5 rounded-2xl bg-surface border border-white/10 space-y-4">
            <div>
              <h2 className="font-semibold text-white">Status Timeline</h2>
              <p className="text-xs text-zinc-500 mt-0.5">
                Simulated order lifecycle &amp; rider progress (not live GPS tracking).
              </p>
            </div>
            <div className="space-y-3">
              {data.status_history.map((h, i) => (
                <div key={i} className="flex items-start gap-3 text-sm">
                  <CheckCircle2 className="h-4 w-4 text-orange-400 mt-0.5 shrink-0" />
                  <div>
                    <p className="font-medium text-white">{h.status}</p>
                    {h.note && <p className="text-xs text-zinc-400">{h.note}</p>}
                    <p className="text-[11px] text-zinc-500 flex items-center gap-1 mt-0.5">
                      <Clock className="h-3 w-3" />
                      {new Date(h.created_at).toLocaleString()}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="p-5 rounded-2xl bg-surface border border-white/10 space-y-3">
            <h2 className="font-semibold text-white">Items</h2>
            {data.order.items.map((item) => (
              <div key={item.id} className="flex justify-between text-sm text-zinc-300">
                <span>
                  {item.quantity}x {item.dish_name}
                </span>
                <span>₹{((item.unit_price_paise * item.quantity) / 100).toFixed(2)}</span>
              </div>
            ))}
            <div className="border-t border-white/10 pt-3 flex justify-between font-semibold text-white">
              <span>Total</span>
              <span>₹{(data.order.total_paise / 100).toFixed(2)}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
