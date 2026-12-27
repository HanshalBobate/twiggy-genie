"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, CheckCircle2, Clock, Download, FastForward, MapPin, Radio, Receipt, Star, UtensilsCrossed } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { GenieDeliveryMap } from "@/components/GenieDeliveryMap";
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
  const [stepping, setStepping] = useState(false);
  const [liveConnected, setLiveConnected] = useState(false);
  const [cancelError, setCancelError] = useState<string | null>(null);
  const [deliveryRating, setDeliveryRating] = useState(5);
  const [restaurantRating, setRestaurantRating] = useState(5);
  const [appRating, setAppRating] = useState(5);
  const [ratingComment, setRatingComment] = useState("");
  const [ratingSaved, setRatingSaved] = useState(false);
  const [ratingBusy, setRatingBusy] = useState(false);
  const [ratingMsg, setRatingMsg] = useState<string | null>(null);

  useEffect(() => {
    if (data?.order.status !== "DELIVERED") return;
    fetch(`/api/proxy/orders/${id}/rating`)
      .then((r) => (r.ok ? r.json() : null))
      .then((existing) => {
        if (!existing) return;
        setDeliveryRating(existing.delivery_person_rating || 5);
        setRestaurantRating(existing.restaurant_rating || 5);
        setAppRating(existing.app_rating || 5);
        setRatingComment(existing.comment || "");
        setRatingSaved(true);
      })
      .catch(() => {});
  }, [data?.order.status, id]);

  function escHtml(raw: string): string {
    return raw
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function handleDownloadReceipt() {
    if (!data) return;
    const rows = data.order.items
      .map(
        (it) =>
          `<tr><td>${it.quantity}× ${escHtml(it.dish_name)}</td><td style="text-align:right">₹${(
            (it.unit_price_paise * it.quantity) /
            100
          ).toFixed(2)}</td></tr>`
      )
      .join("");
    const restName = escHtml(data.restaurant?.name || "Twiggy Genie Kitchen");
    const restCity = escHtml(data.restaurant?.city || "");
    const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Twiggy Genie Receipt — Order #${data.order.id}</title>
<style>
  body { font-family: system-ui, -apple-system, sans-serif; background: #170f1f; color: #f6f0f8; padding: 32px; }
  .card { max-width: 560px; margin: 0 auto; background: #22172c; border: 1px solid #3c2b4c; border-radius: 16px; padding: 28px; }
  h1 { margin: 0 0 4px; color: #ffbd45; font-size: 22px; }
  .muted { color: #ae9db8; font-size: 13px; margin: 0; }
  table { width: 100%; border-collapse: collapse; margin: 20px 0; font-size: 14px; }
  td { padding: 8px 0; border-bottom: 1px solid rgba(255,255,255,0.08); }
  .totals td { border: none; padding: 4px 0; }
  .grand { font-weight: 700; font-size: 17px; color: #ffd27a; border-top: 1px dashed #6d5a79 !important; padding-top: 10px !important; }
  @media print { body { background: #fff; color: #111; } .card { background: #fff; border-color: #ccc; } h1, .grand { color: #111; } .muted { color: #555; } }
</style>
</head>
<body>
  <div class="card">
    <h1>Twiggy Genie Receipt</h1>
    <p class="muted">Order #${data.order.id} · ${escHtml(data.order.status)}</p>
    <p class="muted" style="margin-top:8px">${restName}${restCity ? ` · ${restCity}` : ""}</p>
    <p class="muted">Issued: ${escHtml(new Date().toLocaleString())}</p>
    <table>${rows}</table>
    <table class="totals">
      <tr><td class="muted">Subtotal</td><td style="text-align:right">₹${(data.order.subtotal_paise / 100).toFixed(2)}</td></tr>
      <tr><td class="muted">Delivery fee</td><td style="text-align:right">₹${(data.order.delivery_fee_paise / 100).toFixed(2)}</td></tr>
      <tr><td class="grand">Total Paid</td><td class="grand" style="text-align:right">₹${(data.order.total_paise / 100).toFixed(2)}</td></tr>
    </table>
    <p class="muted" style="margin-top:16px">Thank you for ordering with Twiggy Genie!</p>
  </div>
</body>
</html>`;
    const blob = new Blob([html], { type: "text/html;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `twiggy-genie-receipt-order-${data.order.id}.html`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function handleSubmitRating(e: React.FormEvent) {
    e.preventDefault();
    if (ratingBusy) return;
    setRatingBusy(true);
    setRatingMsg(null);
    try {
      const res = await fetch(`/api/proxy/orders/${id}/rating`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          delivery_person_rating: deliveryRating,
          restaurant_rating: restaurantRating,
          app_rating: appRating,
          comment: ratingComment.trim() || null,
        }),
      });
      if (res.ok) {
        setRatingSaved(true);
        setRatingMsg("Thanks! Your rating has been saved.");
      } else {
        const err = await res.json().catch(() => ({}));
        setRatingMsg(typeof err.detail === "string" ? err.detail : "Could not save rating.");
      }
    } catch {
      setRatingMsg("Network error while saving your rating.");
    } finally {
      setRatingBusy(false);
    }
  }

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
    const controller = new AbortController();
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;

    async function connectStream() {
      try {
        const res = await fetch(`/api/proxy/orders/${id}/stream`, {
          signal: controller.signal,
        });
        if (!res.ok || !res.body) {
          setLiveConnected(false);
          return;
        }
        setLiveConnected(true);
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const chunks = buffer.split("\n\n");
          buffer = chunks.pop() || "";
          for (const chunk of chunks) {
            const evLine = chunk.split("\n").find((l) => l.startsWith("event: "));
            const dataLine = chunk.split("\n").find((l) => l.startsWith("data: "));
            if (evLine?.slice(7).trim() === "order_status" && dataLine) {
              try {
                setData(JSON.parse(dataLine.slice(6)));
                setLoading(false);
              } catch {
                // ignore malformed chunk
              }
            }
          }
        }
      } catch {
        setLiveConnected(false);
      }
      if (!controller.signal.aborted) {
        reconnectTimer = setTimeout(connectStream, 5000);
      }
    }

    connectStream();
    return () => {
      controller.abort();
      if (reconnectTimer) clearTimeout(reconnectTimer);
    };
  }, [id, load]);

  async function handleSimulateStep() {
    if (stepping) return;
    setStepping(true);
    setCancelError(null);
    try {
      const res = await fetch(`/api/proxy/orders/${id}/simulate-step`, { method: "POST" });
      if (res.ok) {
        setData(await res.json());
      } else {
        const err = await res.json().catch(() => ({}));
        setCancelError(typeof err.detail === "string" ? err.detail : "Could not advance order status.");
      }
    } finally {
      setStepping(false);
    }
  }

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
                  <span
                    className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-medium border ${
                      liveConnected
                        ? "bg-emerald-500/12 border-emerald-400/35 text-emerald-200"
                        : "bg-white/5 border-white/10 text-zinc-400"
                    }`}
                  >
                    <Radio className={`h-3 w-3 ${liveConnected ? "animate-pulse" : ""}`} />
                    {liveConnected ? "Live SSE" : "Syncing"}
                  </span>
                  {data.order.estimated_delivery_minutes !== null && (
                    <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-orange-500/12 border border-orange-400/25 text-xs font-medium text-orange-200">
                      <Clock className="h-3.5 w-3.5" />
                      Est. {data.order.estimated_delivery_minutes} mins (simulated)
                    </span>
                  )}
                  {!["DELIVERED", "CANCELLED", "REJECTED", "DELIVERY_FAILED"].includes(data.order.status) && (
                    <button
                      type="button"
                      disabled={stepping}
                      onClick={handleSimulateStep}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-orange-500/15 hover:bg-orange-500/25 border border-orange-400/35 text-orange-200 text-xs font-semibold disabled:opacity-50 transition-colors"
                    >
                      <FastForward className="h-3.5 w-3.5" />
                      {stepping ? "Advancing..." : "Simulate next step"}
                    </button>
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

            <GenieDeliveryMap
              status={data.order.status}
              restaurantName={data.restaurant?.name}
              city={data.restaurant?.city}
              etaMinutes={data.order.estimated_delivery_minutes}
            />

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
                    Simulated order lifecycle pushed live via SSE (not live GPS).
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
                {data.order.status === "DELIVERED" && (
                  <button
                    type="button"
                    onClick={handleDownloadReceipt}
                    className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold transition-colors shadow-[0_8px_20px_-8px_rgba(255,178,36,0.55)]"
                  >
                    <Download className="h-4 w-4" />
                    Download Receipt
                  </button>
                )}
              </div>
            </div>

            {data.order.status === "DELIVERED" && (
              <form
                onSubmit={handleSubmitRating}
                className="p-5 sm:p-6 rounded-2xl card-elevated border border-orange-400/25 space-y-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="font-semibold text-white">Rate Your Experience</h2>
                    <p className="text-xs text-zinc-400 mt-0.5">
                      Share quick feedback on your delivery, restaurant, and Twiggy Genie.
                    </p>
                  </div>
                  {ratingSaved && (
                    <span className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-emerald-500/15 border border-emerald-400/30 text-emerald-200">
                      Rated
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  {[
                    { label: "Delivery Personnel", value: deliveryRating, setter: setDeliveryRating },
                    { label: "Restaurant", value: restaurantRating, setter: setRestaurantRating },
                    { label: "Twiggy Genie App", value: appRating, setter: setAppRating },
                  ].map((group) => (
                    <div key={group.label} className="p-3.5 rounded-xl bg-night/60 border border-white/10 space-y-2">
                      <p className="text-xs font-medium text-zinc-200">{group.label}</p>
                      <div className="flex items-center gap-1" role="radiogroup" aria-label={group.label}>
                        {[1, 2, 3, 4, 5].map((n) => (
                          <button
                            key={n}
                            type="button"
                            onClick={() => group.setter(n)}
                            aria-label={`${n} star${n > 1 ? "s" : ""}`}
                            className="p-1 rounded hover:bg-white/5 transition-colors"
                          >
                            <Star
                              className={`h-5 w-5 transition-colors ${
                                n <= group.value
                                  ? "text-orange-400 fill-orange-400"
                                  : "text-zinc-600"
                              }`}
                            />
                          </button>
                        ))}
                      </div>
                    </div>
                  ))}
                </div>

                <textarea
                  value={ratingComment}
                  onChange={(e) => setRatingComment(e.target.value)}
                  maxLength={500}
                  rows={2}
                  placeholder="Optional note about your delivery or food..."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-night/70 border border-white/10 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-400"
                />

                <div className="flex flex-wrap items-center justify-between gap-3">
                  <button
                    type="submit"
                    disabled={ratingBusy}
                    className="px-5 py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold disabled:opacity-50 transition-colors"
                  >
                    {ratingBusy ? "Saving..." : ratingSaved ? "Update Rating" : "Submit Rating"}
                  </button>
                  {ratingMsg && (
                    <p className="text-xs text-emerald-300" role="status">
                      {ratingMsg}
                    </p>
                  )}
                </div>
              </form>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
