"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Package } from "lucide-react";
import type { Order } from "@/lib/types";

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

  return (
    <div className="min-h-dvh bg-night text-zinc-100 px-4 py-8 max-w-4xl mx-auto">
      <div className="flex items-center gap-3 mb-8">
        <Link
          href="/chat"
          className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
        </Link>
        <h1 className="text-2xl font-semibold text-white">Order History</h1>
      </div>

      {loading ? (
        <div role="status" aria-label="Loading orders" className="space-y-3">
          {[0, 1, 2].map((i) => <div key={i} className="h-20 rounded-2xl bg-surface animate-pulse" />)}
        </div>
      ) : failed ? (
        <p role="alert" className="text-red-300">Orders could not be loaded. Refresh to try again.</p>
      ) : orders.length === 0 ? (
        <div className="p-12 rounded-2xl bg-surface border border-white/10 text-center">
          <Package className="h-8 w-8 text-zinc-600 mx-auto mb-3" />
          <p className="text-zinc-300 font-medium">No orders yet</p>
          <Link
            href="/chat"
            className="inline-block mt-4 px-4 py-2 rounded-xl bg-orange-500 text-night text-sm font-medium"
          >
            Order with Genie
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {orders.map((order) => (
            <Link
              key={order.id}
              href={`/orders/${order.id}`}
              className="block p-4 rounded-2xl bg-surface hover:bg-raised border border-white/10 transition-colors"
            >
              <div className="flex items-center justify-between gap-4">
                <div>
                  <p className="font-medium text-white">Order #{order.id}</p>
                  <p className="text-xs text-zinc-400 mt-0.5">
                    {order.restaurant_id || "Restaurant"} ·{" "}
                    {new Date(order.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="text-right">
                  <span className="inline-block px-2.5 py-0.5 rounded-full text-xs font-medium bg-orange-500/15 text-orange-300">
                    {order.status}
                  </span>
                  <p className="text-sm font-semibold text-white mt-1">
                    ₹{(order.total_paise / 100).toFixed(2)}
                  </p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
