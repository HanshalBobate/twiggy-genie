"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, Check, Copy, Lock, Plus, ShoppingCart, Trash2, Users } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

interface GroupItem {
  id: number;
  participant_name: string;
  dish_id: string;
  dish_name: string;
  unit_price_paise: number;
  quantity: number;
  line_total_paise: number;
}

interface GroupDetail {
  id: number;
  share_code: string;
  title: string;
  note: string | null;
  status: string;
  is_host: boolean;
  restaurant_id: string | null;
  restaurant: { id: string; name: string; city: string; cuisine: string } | null;
  items: GroupItem[];
  participants: { name: string; subtotal_paise: number }[];
  subtotal_paise: number;
  delivery_fee_paise: number;
  total_paise: number;
}

interface MenuDish {
  id: string;
  name: string;
  veg_type: string;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price_paise: number;
}

interface RestaurantOption {
  id: string;
  name: string;
  city: string;
  cuisine: string;
}

export default function SharedGroupOrderPage({
  params,
}: {
  params: Promise<{ code: string }>;
}) {
  const { code } = use(params);
  const router = useRouter();
  const [group, setGroup] = useState<GroupDetail | null>(null);
  const [menu, setMenu] = useState<MenuDish[]>([]);
  const [restaurants, setRestaurants] = useState<RestaurantOption[]>([]);
  const [pickerRestId, setPickerRestId] = useState<string>("");
  const [friendName, setFriendName] = useState("");
  const [participantToken, setParticipantToken] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [notFound, setNotFound] = useState(false);

  useEffect(() => {
    try {
      const savedName = localStorage.getItem(`tg_group_name_${code}`);
      const savedTok = localStorage.getItem(`tg_group_tok_${code}`);
      if (savedName) setFriendName(savedName);
      if (savedTok) setParticipantToken(savedTok);
    } catch {
      // ignore storage errors
    }
  }, [code]);

  const loadGroup = useCallback(async () => {
    const res = await fetch(`/api/proxy/group-orders/${code}`);
    if (res.status === 404) {
      setNotFound(true);
      return;
    }
    if (res.ok) {
      const d: GroupDetail = await res.json();
      setGroup(d);
      const rid = d.restaurant_id || pickerRestId;
      if (rid) {
        const mr = await fetch(`/api/proxy/restaurants/${rid}/menu`);
        if (mr.ok) {
          const md = await mr.json();
          setMenu(md.dishes || md.items || []);
        }
      } else {
        const rr = await fetch("/api/proxy/restaurants?limit=25");
        if (rr.ok) {
          const rd = await rr.json();
          const list: RestaurantOption[] = rd.items || rd.restaurants || [];
          setRestaurants(list);
          if (list.length > 0) setPickerRestId((prev) => prev || list[0].id);
        }
      }
    }
  }, [code, pickerRestId]);

  useEffect(() => {
    loadGroup();
    const timer = setInterval(loadGroup, 5000);
    return () => clearInterval(timer);
  }, [loadGroup]);

  async function addDish(dishId: string) {
    setError(null);
    setInfo(null);
    const trimmed = friendName.trim();
    if (!trimmed) {
      setError("Enter your name first so the host knows which item is yours.");
      return;
    }
    try {
      localStorage.setItem(`tg_group_name_${code}`, trimmed);
    } catch {
      // ignore
    }
    const res = await fetch(`/api/proxy/group-orders/${code}/items`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        participant_name: trimmed,
        dish_id: dishId,
        quantity: 1,
        participant_token: participantToken,
      }),
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      setError(typeof d.detail === "string" ? d.detail : "Could not add item.");
      return;
    }
    if (d.participant_token) {
      setParticipantToken(d.participant_token);
      try {
        localStorage.setItem(`tg_group_tok_${code}`, d.participant_token);
      } catch {
        // ignore
      }
    }
    setGroup(d);
    setInfo("Item added to the group order!");
    await loadGroup();
  }

  async function removeItem(itemId: number) {
    setError(null);
    const headers: Record<string, string> = {};
    if (participantToken) headers["x-participant-token"] = participantToken;
    const res = await fetch(`/api/proxy/group-orders/${code}/items/${itemId}`, {
      method: "DELETE",
      headers,
    });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      setError(typeof d.detail === "string" ? d.detail : "Could not remove item.");
      return;
    }
    setGroup(d);
  }

  async function handleClose() {
    setError(null);
    const res = await fetch(`/api/proxy/group-orders/${code}/close`, { method: "POST" });
    if (res.ok) setGroup(await res.json());
  }

  async function handleLoadToCart() {
    setError(null);
    const res = await fetch(`/api/proxy/group-orders/${code}/load-to-cart`, { method: "POST" });
    const d = await res.json().catch(() => ({}));
    if (!res.ok) {
      setError(typeof d.detail === "string" ? d.detail : "Could not load items into your cart.");
      return;
    }
    router.push("/chat");
  }

  function copyLink() {
    navigator.clipboard?.writeText(window.location.href).catch(() => {});
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  if (notFound) {
    return (
      <div className="min-h-dvh bg-genie-ambient flex items-center justify-center p-6">
        <div className="max-w-md w-full p-8 rounded-2xl card-elevated text-center space-y-3">
          <p className="text-lg font-bold text-white">Group order not found</p>
          <p className="text-sm text-zinc-400">Check the shared link with your host.</p>
          <Link href="/" className="inline-block px-4 py-2 rounded-xl bg-orange-500 text-night text-sm font-semibold">
            Go home
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-dvh bg-genie-ambient text-zinc-100">
      <header className="sticky top-0 z-20 border-b border-white/10 bg-night/80 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link href="/group" className="p-2 rounded-xl bg-surface border border-white/10 text-zinc-300 hover:text-white" aria-label="Back to group orders">
              <ArrowLeft className="h-4 w-4" />
            </Link>
            <div className="min-w-0">
              <h1 className="text-base sm:text-lg font-bold text-white truncate flex items-center gap-2">
                <Users className="h-4 w-4 text-orange-400 shrink-0" />
                {group?.title || "Loading group order..."}
              </h1>
              <p className="text-[11px] text-zinc-400 truncate">
                {group?.restaurant ? `${group.restaurant.name} · ${group.restaurant.city}` : "Shared room · auto-updates every 5s"}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={copyLink}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-surface border border-white/10 text-xs text-zinc-200 hover:border-orange-400/35"
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? "Copied!" : "Share link"}
            </button>
            <div className="hidden md:block">
              <BrandLogo size="sm" />
            </div>
          </div>
        </div>
      </header>

      <main className="px-4 sm:px-6 py-6 max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-[1.45fr_1fr] gap-6 items-start">
        {/* Left: Friend name + Menu */}
        <section className="space-y-4">
          {error && (
            <div role="alert" className="p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-sm text-red-300">
              {error}
            </div>
          )}
          {info && (
            <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-400/30 text-xs text-emerald-200">
              {info}
            </div>
          )}

          {group?.note && (
            <div className="p-3.5 rounded-xl bg-orange-500/10 border border-orange-400/25 text-xs text-orange-200">
              Host note: {group.note}
            </div>
          )}

          {group?.status === "OPEN" && (
            <div className="p-4 rounded-2xl card-elevated space-y-3">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs text-zinc-400 mb-1">Your name (no login needed)</label>
                  <input
                    value={friendName}
                    onChange={(e) => setFriendName(e.target.value)}
                    placeholder="e.g., Rohan"
                    className="w-full px-3.5 py-2 rounded-xl bg-night border border-white/10 text-sm text-white focus:border-orange-500 focus:outline-none"
                  />
                </div>
                {!group.restaurant_id && restaurants.length > 0 && (
                  <div>
                    <label className="block text-xs text-zinc-400 mb-1">Pick restaurant (locks room)</label>
                    <select
                      value={pickerRestId}
                      onChange={(e) => setPickerRestId(e.target.value)}
                      className="w-full px-3.5 py-2 rounded-xl bg-night border border-white/10 text-sm text-white focus:border-orange-500 focus:outline-none"
                    >
                      {restaurants.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.name} ({r.city})
                        </option>
                      ))}
                    </select>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="space-y-2.5">
            <h2 className="text-sm font-semibold text-white">
              Menu {group?.restaurant ? `· ${group.restaurant.name}` : ""}
            </h2>
            {menu.length === 0 ? (
              <div className="p-8 rounded-2xl card-elevated text-center text-xs text-zinc-400">
                Loading menu...
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {menu.slice(0, 20).map((dish) => (
                  <div key={dish.id} className="p-4 rounded-xl card-elevated flex flex-col justify-between gap-3">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <p className="text-sm font-semibold text-white leading-snug">{dish.name}</p>
                        <span className="font-mono text-sm font-bold text-orange-300 shrink-0">
                          ₹{(dish.price_paise / 100).toFixed(0)}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1.5 mt-2 text-[10px]">
                        <span className={`px-2 py-0.5 rounded-full border ${
                          dish.veg_type === "veg"
                            ? "bg-emerald-500/10 border-emerald-400/30 text-emerald-200"
                            : "bg-red-500/10 border-red-400/30 text-red-200"
                        }`}>
                          {dish.veg_type}
                        </span>
                        {dish.jain_friendly && (
                          <span className="px-2 py-0.5 rounded-full bg-teal-500/10 border border-teal-400/30 text-teal-200">
                            Jain
                          </span>
                        )}
                        {dish.allergens?.length > 0 && (
                          <span className="px-2 py-0.5 rounded-full bg-amber-500/10 border border-amber-400/30 text-amber-200">
                            Contains: {dish.allergens.join(", ")}
                          </span>
                        )}
                      </div>
                    </div>
                    {group?.status === "OPEN" && (
                      <button
                        type="button"
                        onClick={() => addDish(dish.id)}
                        className="w-full py-1.5 rounded-lg bg-orange-500/15 hover:bg-orange-500 hover:text-night border border-orange-400/35 text-xs font-semibold text-orange-200 inline-flex items-center justify-center gap-1 transition-colors"
                      >
                        <Plus className="h-3.5 w-3.5" />
                        Add
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        </section>

        {/* Right: Live Group Bill */}
        <aside className="p-5 rounded-2xl card-elevated space-y-4 lg:sticky lg:top-22">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-white">Live Group Cart</h2>
            <span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold border ${
              group?.status === "OPEN"
                ? "bg-emerald-500/15 border-emerald-400/35 text-emerald-300"
                : "bg-orange-500/15 border-orange-400/35 text-orange-300"
            }`}>
              {group?.status || "OPEN"}
            </span>
          </div>

          {group && group.items.length === 0 ? (
            <p className="text-xs text-zinc-500 py-6 text-center">No items added yet. Share the link with friends!</p>
          ) : (
            <div className="space-y-2 max-h-80 overflow-y-auto">
              {group?.items.map((it) => (
                <div key={it.id} className="p-3 rounded-xl bg-night/80 border border-white/10 flex items-center justify-between gap-2 text-xs">
                  <div className="min-w-0">
                    <p className="font-medium text-white truncate">
                      {it.quantity}× {it.dish_name}
                    </p>
                    <p className="text-[11px] text-orange-300">{it.participant_name}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="font-mono text-zinc-200">₹{(it.line_total_paise / 100).toFixed(0)}</span>
                    {group.status === "OPEN" && (
                      <button
                        type="button"
                        onClick={() => removeItem(it.id)}
                        aria-label={`Remove ${it.dish_name}`}
                        className="p-1 text-zinc-500 hover:text-red-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}

          {group && group.participants.length > 0 && (
            <div className="border-t border-white/10 pt-3 space-y-1 text-xs">
              <p className="text-zinc-400 font-medium mb-1">Split by person</p>
              {group.participants.map((p) => (
                <div key={p.name} className="flex justify-between text-zinc-300">
                  <span>{p.name}</span>
                  <span className="font-mono">₹{(p.subtotal_paise / 100).toFixed(2)}</span>
                </div>
              ))}
            </div>
          )}

          {group && (
            <div className="border-t border-dashed border-white/15 pt-3 space-y-1 text-xs">
              <div className="flex justify-between text-zinc-400">
                <span>Subtotal</span>
                <span className="font-mono">₹{(group.subtotal_paise / 100).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-zinc-400">
                <span>Delivery fee</span>
                <span className="font-mono">₹{(group.delivery_fee_paise / 100).toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-sm font-bold text-white pt-1">
                <span>Group Total</span>
                <span className="font-mono text-orange-300">₹{(group.total_paise / 100).toFixed(2)}</span>
              </div>
            </div>
          )}

          {group?.is_host && group.items.length > 0 && group.status !== "LOADED" && (
            <div className="space-y-2 pt-1">
              <button
                type="button"
                onClick={handleLoadToCart}
                className="w-full py-2.5 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold inline-flex items-center justify-center gap-1.5"
              >
                <ShoppingCart className="h-4 w-4" />
                Load into my cart &amp; checkout
              </button>
              {group.status === "OPEN" && (
                <button
                  type="button"
                  onClick={handleClose}
                  className="w-full py-2 rounded-xl bg-white/5 hover:bg-white/10 border border-white/10 text-xs text-zinc-300 inline-flex items-center justify-center gap-1.5"
                >
                  <Lock className="h-3.5 w-3.5" />
                  Close room to new edits
                </button>
              )}
            </div>
          )}
        </aside>
      </main>
    </div>
  );
}
