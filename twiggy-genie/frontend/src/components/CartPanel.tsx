"use client";

import { ArrowRight, Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
import { EmptyCartIllustration } from "@/components/FoodVisuals";
import type { Cart } from "@/lib/types";

interface CartPanelProps {
  cart: Cart | null;
  loading: boolean;
  onUpdateQty: (itemId: number, quantity: number) => void;
  onRemoveItem: (itemId: number) => void;
  onPreviewOrder: () => void;
}

export function CartPanel({
  cart,
  loading,
  onUpdateQty,
  onRemoveItem,
  onPreviewOrder,
}: CartPanelProps) {
  const items = cart?.items ?? [];
  const subtotal = (cart?.subtotal_paise ?? 0) / 100;
  const totalUnits = items.reduce((acc, it) => acc + it.quantity, 0);

  return (
    <div className="flex flex-col h-full bg-surface/95 border-l border-white/10">
      <div className="p-4 border-b border-white/10 flex items-center justify-between bg-night/30">
        <div className="flex items-center gap-2.5">
          <span className="h-8 w-8 rounded-lg bg-orange-500/15 border border-orange-400/25 flex items-center justify-center text-orange-400">
            <ShoppingBag className="h-4 w-4" />
          </span>
          <div>
            <h2 className="font-semibold text-sm text-white leading-tight">Your Cart</h2>
            <p className="text-[11px] text-zinc-400">
              {totalUnits > 0 ? `${totalUnits} item${totalUnits === 1 ? "" : "s"}` : "Empty"}
            </p>
          </div>
        </div>
        {cart?.restaurant_id && (
          <span className="text-[11px] font-mono px-2.5 py-1 rounded-full bg-orange-500/10 border border-orange-400/25 text-orange-200">
            {cart.restaurant_id}
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {loading && items.length === 0 ? (
          <div className="space-y-2.5" role="status" aria-label="Loading cart">
            {[0, 1].map((i) => (
              <div key={i} className="h-24 rounded-xl bg-night/60 animate-pulse border border-white/5" />
            ))}
          </div>
        ) : items.length === 0 ? (
          <div className="flex flex-col items-center justify-center text-center py-12 px-3">
            <EmptyCartIllustration className="h-24 w-24 mb-2 opacity-90" />
            <p className="text-sm font-medium text-zinc-200">Your cart is empty</p>
            <p className="text-xs text-zinc-500 mt-1 max-w-[200px] leading-relaxed">
              Ask Genie to find dishes and add your favorites here.
            </p>
          </div>
        ) : (
          items.map((item) => (
            <div
              key={item.id}
              className="p-3.5 rounded-xl bg-night/80 border border-white/10 hover:border-orange-400/25 transition-colors space-y-2.5"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-white leading-snug">{item.dish_name}</p>
                  <p className="text-xs text-zinc-400 mt-0.5">
                    ₹{(item.unit_price_paise / 100).toFixed(2)} each
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveItem(item.id)}
                  aria-label={`Remove ${item.dish_name}`}
                  className="p-2 text-zinc-500 hover:text-red-400 hover:bg-red-500/10 rounded-lg transition-colors"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="flex items-center justify-between">
                <div className="inline-flex items-center gap-1.5 bg-surface border border-white/10 rounded-lg p-0.5">
                  <button
                    type="button"
                    onClick={() =>
                      item.quantity > 1
                        ? onUpdateQty(item.id, item.quantity - 1)
                        : onRemoveItem(item.id)
                    }
                    aria-label="Decrease quantity"
                    className="p-1.5 rounded-md text-zinc-300 hover:text-white hover:bg-white/10 transition-colors"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="text-xs font-semibold w-5 text-center text-white">{item.quantity}</span>
                  <button
                    type="button"
                    onClick={() => onUpdateQty(item.id, item.quantity + 1)}
                    aria-label="Increase quantity"
                    className="p-1.5 rounded-md text-zinc-300 hover:text-white hover:bg-white/10 transition-colors"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
                <span className="text-sm font-bold text-orange-200">
                  ₹{(item.line_total_paise / 100).toFixed(2)}
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      {items.length > 0 && (
        <div className="p-4 border-t border-white/10 space-y-3 bg-night/40">
          <div className="space-y-1 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-zinc-400">Subtotal</span>
              <span className="text-sm font-bold text-white">₹{subtotal.toFixed(2)}</span>
            </div>
            <p className="text-[11px] text-zinc-500">
              Delivery fee &amp; guardrails calculated in preview.
            </p>
          </div>
          <button
            type="button"
            onClick={onPreviewOrder}
            className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold transition-colors inline-flex items-center justify-center gap-1.5 shadow-[0_8px_20px_-8px_rgba(255,178,36,0.55)]"
          >
            Preview order
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
