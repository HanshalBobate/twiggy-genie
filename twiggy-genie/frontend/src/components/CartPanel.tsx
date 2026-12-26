"use client";

import { Minus, Plus, ShoppingBag, Trash2 } from "lucide-react";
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

  return (
    <div className="flex flex-col h-full bg-[#13151b] border-l border-white/10">
      <div className="p-4 border-b border-white/10 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-4 w-4 text-orange-400" />
          <h2 className="font-semibold text-sm text-white">Your Cart</h2>
        </div>
        {cart?.restaurant_id && (
          <span className="text-xs px-2 py-0.5 rounded-full bg-white/5 text-zinc-300">
            {cart.restaurant_id}
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {loading && items.length === 0 ? (
          <div className="text-sm text-zinc-500">Loading cart...</div>
        ) : items.length === 0 ? (
          <div className="text-center py-12">
            <ShoppingBag className="h-8 w-8 text-zinc-600 mx-auto mb-2" />
            <p className="text-sm text-zinc-400">Your cart is empty</p>
            <p className="text-xs text-zinc-500 mt-1">
              Ask Genie to find dishes and add them here.
            </p>
          </div>
        ) : (
          items.map((item) => (
            <div
              key={item.id}
              className="p-3 rounded-xl bg-[#0b0c10] border border-white/10 space-y-2"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-white">{item.dish_name}</p>
                  <p className="text-xs text-zinc-400">
                    ₹{(item.unit_price_paise / 100).toFixed(2)} each
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => onRemoveItem(item.id)}
                  aria-label={`Remove ${item.dish_name}`}
                  className="p-1 text-zinc-500 hover:text-red-400 transition-colors"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="flex items-center justify-between">
                <div className="inline-flex items-center gap-2 bg-[#13151b] border border-white/10 rounded-lg px-2 py-1">
                  <button
                    type="button"
                    onClick={() =>
                      item.quantity > 1
                        ? onUpdateQty(item.id, item.quantity - 1)
                        : onRemoveItem(item.id)
                    }
                    aria-label="Decrease quantity"
                    className="p-0.5 text-zinc-300 hover:text-white"
                  >
                    <Minus className="h-3.5 w-3.5" />
                  </button>
                  <span className="text-xs font-medium w-4 text-center">{item.quantity}</span>
                  <button
                    type="button"
                    onClick={() => onUpdateQty(item.id, item.quantity + 1)}
                    aria-label="Increase quantity"
                    className="p-0.5 text-zinc-300 hover:text-white"
                  >
                    <Plus className="h-3.5 w-3.5" />
                  </button>
                </div>
                <span className="text-sm font-medium text-white">
                  ₹{(item.line_total_paise / 100).toFixed(2)}
                </span>
              </div>
            </div>
          ))
        )}
      </div>

      {items.length > 0 && (
        <div className="p-4 border-t border-white/10 space-y-3 bg-[#13151b]">
          <div className="flex items-center justify-between text-sm">
            <span className="text-zinc-400">Subtotal</span>
            <span className="font-semibold text-white">₹{subtotal.toFixed(2)}</span>
          </div>
          <button
            type="button"
            onClick={onPreviewOrder}
            className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-white text-sm font-medium transition-colors"
          >
            Preview &amp; Checkout
          </button>
        </div>
      )}
    </div>
  );
}
