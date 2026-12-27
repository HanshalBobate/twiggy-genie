"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  History,
  LogOut,
  Menu,
  MessageSquarePlus,
  Send,
  ShoppingBag,
  Sparkles,
  User as UserIcon,
  X,
} from "lucide-react";
import { CartPanel } from "@/components/CartPanel";
import { ToolTraceCard } from "@/components/ToolTraceCard";
import type {
  Cart,
  ChatMessage,
  ChatSessionSummary,
  OrderPreview,
  ToolTrace,
  User,
} from "@/lib/types";

const SUGGESTED_PROMPTS = [
  "Spicy food under ₹300.",
  "Find vegetarian meals nearby.",
  "Something Jain-friendly.",
  "Food arriving within 30 minutes.",
];

export default function ChatPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [cart, setCart] = useState<Cart | null>(null);
  const [cartLoading, setCartLoading] = useState(false);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [activeConstraints, setActiveConstraints] = useState<Record<string, unknown>>({});
  const [highValueAck, setHighValueAck] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileCartOpen, setMobileCartOpen] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadCart = useCallback(async () => {
    setCartLoading(true);
    try {
      const res = await fetch("/api/proxy/cart");
      if (res.ok) {
        setCart(await res.json());
      }
    } finally {
      setCartLoading(false);
    }
  }, []);

  const loadSessions = useCallback(async () => {
    const res = await fetch("/api/proxy/chat/sessions");
    if (res.ok) {
      setSessions(await res.json());
    }
  }, []);

  useEffect(() => {
    async function init() {
      const meRes = await fetch("/api/proxy/auth/me");
      if (meRes.status === 401) {
        router.push("/login");
        return;
      }
      if (meRes.ok) {
        setUser(await meRes.json());
        await Promise.all([loadCart(), loadSessions()]);
      }
    }
    init();
  }, [router, loadCart, loadSessions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, preview, actionError]);

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
  }

  async function sendMessage(text: string) {
    const trimmed = text.trim();
    if (!trimmed || streaming) return;

    setInput("");
    setActionError(null);
    setStreaming(true);
    const userMsgId = `u-${Date.now()}`;
    const assistantMsgId = `a-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      { id: userMsgId, role: "user", content: trimmed },
      { id: assistantMsgId, role: "assistant", content: "", tool_traces: [] },
    ]);

    try {
      const res = await fetch("/api/proxy/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: trimmed,
          session_id: sessionId,
          stream: true,
        }),
      });

      if (!res.ok || !res.body) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantMsgId
              ? { ...m, content: "Genie could not be reached. Send your message again." }
              : m
          )
        );
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split("\n\n");
        buffer = parts.pop() || "";

        for (const chunk of parts) {
          const lines = chunk.split("\n");
          const eventLine = lines.find((l) => l.startsWith("event: "));
          const dataLine = lines.find((l) => l.startsWith("data: "));
          if (!eventLine || !dataLine) continue;

          const eventName = eventLine.slice(7).trim();
          const data = JSON.parse(dataLine.slice(6));

          if (eventName === "message_start" && data.session_id) {
            setSessionId(data.session_id);
          } else if (eventName === "tool_call_start") {
            const trace: ToolTrace = {
              tool: data.tool,
              status: "Running",
              summary: data.summary || data.tool,
            };
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId
                  ? { ...m, tool_traces: [...(m.tool_traces || []), trace] }
                  : m
              )
            );
          } else if (eventName === "tool_call_result") {
            setMessages((prev) =>
              prev.map((m) => {
                if (m.id !== assistantMsgId) return m;
                const updated = (m.tool_traces || []).map((t) =>
                  t.tool === data.tool && t.status === "Running"
                    ? { ...t, status: data.status, result: data.result }
                    : t
                );
                return { ...m, tool_traces: updated };
              })
            );
          } else if (eventName === "cart_updated") {
            await loadCart();
          } else if (eventName === "confirmation_required" && data.preview) {
            setPreview(data.preview);
          } else if (eventName === "order_placed") {
            setPreview(null);
            await loadCart();
          } else if (eventName === "text_delta") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantMsgId ? { ...m, content: m.content + (data.delta || "") } : m
              )
            );
          } else if (eventName === "message_complete" && data.constraints) {
            setActiveConstraints(data.constraints);
          }
        }
      }
      await loadSessions();
    } catch {
      await loadCart().catch(() => {});
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantMsgId
            ? { ...m, content: `${m.content}${m.content ? "\n\n" : ""}Connection interrupted. Check your cart before retrying.` }
            : m
        )
      );
    } finally {
      setStreaming(false);
    }
  }

  async function handleUpdateQty(itemId: number, quantity: number) {
    try {
      const res = await fetch(`/api/proxy/cart/items/${itemId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quantity }),
      });
      if (res.ok) {
        setCart(await res.json());
        setPreview(null);
        setActionError(null);
      } else {
        const err = await res.json().catch(() => ({}));
        setActionError(
          typeof err.detail === "string"
            ? err.detail
            : "Could not update your cart. Try again."
        );
      }
    } catch {
      setActionError("Network error while updating your cart. Please check your cart.");
    }
  }

  async function handleRemoveItem(itemId: number) {
    try {
      const res = await fetch(`/api/proxy/cart/items/${itemId}`, { method: "DELETE" });
      if (res.ok) {
        setCart(await res.json());
        setPreview(null);
        setActionError(null);
      } else {
        const err = await res.json().catch(() => ({}));
        setActionError(
          typeof err.detail === "string"
            ? err.detail
            : "Could not update your cart. Try again."
        );
      }
    } catch {
      setActionError("Network error while removing item from your cart.");
    }
  }

  async function handlePreviewOrder() {
    const res = await fetch("/api/proxy/orders/preview", { method: "POST" });
    if (res.ok) {
      setPreview(await res.json());
      setActionError(null);
      setMobileCartOpen(false);
    } else {
      const err = await res.json().catch(() => ({}));
      setActionError(typeof err.detail === "string" ? err.detail : "Could not preview your order.");
      setMobileCartOpen(false);
    }
  }

  async function handleConfirmOrder() {
    if (!preview || placing) return;
    setActionError(null);
    const isHighValue = preview.total_paise > 200000;
    if (isHighValue && !highValueAck) {
      setActionError("Please check the high-value order approval box before confirming.");
      return;
    }
    setPlacing(true);
    try {
      const res = await fetch("/api/proxy/orders/place", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          confirmation_id: preview.confirmation_id,
          confirm_high_value: isHighValue ? highValueAck : false,
        }),
      });
      if (res.ok) {
        const order = await res.json();
        setPreview(null);
        setHighValueAck(false);
        await loadCart();
        router.push(`/orders/${order.id}`);
        return;
      } else {
        const err = await res.json().catch(() => ({ detail: "Could not place order." }));
        setActionError(typeof err.detail === "string" ? err.detail : "Could not place order.");
        setPlacing(false);
      }
    } catch {
      setActionError("Network error while placing your order. Check Order History before retrying.");
      setPlacing(false);
    }
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-surface border-r border-white/10 p-4">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-orange-400" />
          <span className="font-semibold text-white">Twiggy Genie</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileNavOpen(false)}
          className="lg:hidden p-1 text-zinc-400 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <button
        type="button"
        onClick={() => {
          setSessionId(null);
          setMessages([]);
          setPreview(null);
          setMobileNavOpen(false);
        }}
        className="w-full py-2.5 px-3 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-medium flex items-center gap-2 mb-4 transition-colors"
      >
        <MessageSquarePlus className="h-4 w-4" />
        New conversation
      </button>

      <div className="flex-1 overflow-y-auto space-y-1">
        <p className="text-[11px] uppercase tracking-wider text-zinc-500 px-2 mb-2">
          Recent Chats
        </p>
        {sessions.map((s) => (
          <button
            key={s.id}
            type="button"
            onClick={async () => {
              const res = await fetch(`/api/proxy/chat/sessions/${s.id}`);
              if (res.ok) {
                const detail = await res.json();
                setSessionId(detail.id);
                setMessages(
                  detail.messages.map((m: { id: number; role: "user" | "assistant"; content: string; tool_traces?: ToolTrace[] }) => ({
                    id: String(m.id),
                    role: m.role,
                    content: m.content,
                    tool_traces: m.tool_traces || [],
                  }))
                );
                setMobileNavOpen(false);
              }
            }}
            className={`w-full text-left px-3 py-2 rounded-lg text-sm truncate transition-colors ${
              sessionId === s.id
                ? "bg-white/10 text-white"
                : "text-zinc-400 hover:bg-white/5 hover:text-zinc-200"
            }`}
          >
            {s.title || "Untitled conversation"}
          </button>
        ))}
      </div>

      <div className="pt-4 border-t border-white/10 space-y-1">
        <Link
          href="/orders"
          className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-300 hover:bg-white/5"
        >
          <History className="h-4 w-4 text-zinc-400" />
          Order History
        </Link>
        <Link
          href="/profile"
          className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-300 hover:bg-white/5"
        >
          <UserIcon className="h-4 w-4 text-zinc-400" />
          {user?.full_name || user?.email || "Profile"}
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-400 hover:bg-white/5 hover:text-red-300"
        >
          <LogOut className="h-4 w-4" />
          Log out
        </button>
      </div>
    </div>
  );

  return (
    <div className="h-dvh flex flex-col lg:flex-row bg-night overflow-hidden">
      {/* Mobile/Tablet Header */}
      <header className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-white/10 bg-surface">
        <button
          type="button"
          onClick={() => setMobileNavOpen(true)}
          aria-label="Open menu"
          className="p-2 -ml-2 text-zinc-300 hover:text-white"
        >
          <Menu className="h-5 w-5" />
        </button>
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-orange-400" />
          <span className="font-semibold text-sm text-white">Twiggy Genie</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileCartOpen(true)}
          aria-label="Open cart"
          className="relative p-2 -mr-2 text-zinc-300 hover:text-white"
        >
          <ShoppingBag className="h-5 w-5" />
          {(cart?.items?.length ?? 0) > 0 && (
            <span className="absolute top-1 right-1 h-4 w-4 rounded-full bg-orange-500 text-[10px] font-bold flex items-center justify-center text-night">
              {cart?.items.length}
            </span>
          )}
        </button>
      </header>

      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 h-full">{sidebarContent}</aside>

      {/* Mobile Slide-out Nav */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-72 max-w-[80vw] h-full">{sidebarContent}</div>
          <div
            className="flex-1 bg-black/60"
            onClick={() => setMobileNavOpen(false)}
          />
        </div>
      )}

      {/* Center Conversation */}
      <main className="flex-1 flex flex-col min-w-0 h-full">
        <div className="flex-1 overflow-y-auto px-4 sm:px-6 py-6 space-y-6">
          {messages.length === 0 && !preview ? (
            <div className="max-w-2xl mx-auto py-6 sm:py-16">
              <h1 className="text-4xl sm:text-5xl font-bold text-white mb-3">
                What are you craving today?
              </h1>
              <p className="text-zinc-400 mb-6">
                Tell Genie what you want. I&apos;ll find the right food, respect your
                preferences and handle the ordering.
              </p>
              {user?.profile && (
                <p className="mb-6 flex flex-wrap gap-2 text-sm">
                  <span className="text-zinc-400 py-1">Your saved rules</span>
                  {[
                    user.profile.diet,
                    ...(user.profile.allergens || []).map((a) => `no ${a}`),
                    ...(user.profile.budget_paise ? [`budget ₹${user.profile.budget_paise / 100}`] : []),
                  ].map((rule) => (
                    <Link key={rule} href="/profile" className="rounded-full border border-emerald-300/40 text-emerald-200 px-3 py-1">
                      {rule}
                    </Link>
                  ))}
                </p>
              )}
              <div className="divide-y divide-white/10 border-y border-white/10">
                {SUGGESTED_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => sendMessage(prompt)}
                    className="block w-full text-left py-4 px-1 text-zinc-200 hover:text-orange-300 transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="max-w-3xl mx-auto space-y-5">
              {messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex flex-col gap-2 ${
                    m.role === "user" ? "items-end" : "items-start"
                  }`}
                >
                  {m.tool_traces && m.tool_traces.length > 0 && (
                    <div className="w-full space-y-1.5">
                      {m.tool_traces.map((t, idx) => (
                        <ToolTraceCard key={`${m.id}-t-${idx}`} trace={t} />
                      ))}
                    </div>
                  )}
                  <div
                    className={`px-4 py-3 rounded-2xl break-words text-[15px] leading-relaxed max-w-[90%] sm:max-w-[80%] whitespace-pre-wrap ${
                      m.role === "user"
                        ? "rounded-br-sm bg-orange-500 text-night font-medium"
                        : "rounded-bl-sm bg-surface text-zinc-100"
                    }`}
                  >
                    {m.content || (streaming && m === messages[messages.length - 1] ? <span role="status" className="animate-pulse text-zinc-400">Genie is working on it…</span> : "No reply received.")}
                  </div>
                </div>
              ))}

              {preview && (
                <div className="p-5 rounded-2xl bg-surface border border-orange-500/40 space-y-4">
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold text-white">Order Confirmation</h3>
                    <span className="text-xs text-orange-300">
                      Estimated {preview.estimated_delivery_minutes} mins
                    </span>
                  </div>
                  <div className="text-sm text-zinc-300 space-y-1">
                    <p className="font-medium text-white">{preview.restaurant.name}</p>
                    {preview.items.map((it) => {
                      const lineTotalPaise =
                        typeof it.line_total_paise === "number"
                          ? it.line_total_paise
                          : it.unit_price_paise * it.quantity;
                      return (
                        <div key={it.id ?? it.dish_id} className="flex justify-between text-xs text-zinc-400">
                          <span>
                            {it.quantity}x {it.dish_name}
                          </span>
                          <span>₹{(lineTotalPaise / 100).toFixed(2)}</span>
                        </div>
                      );
                    })}
                  </div>
                  <div className="border-t border-white/10 pt-3 text-xs space-y-1">
                    <div className="flex justify-between text-zinc-400">
                      <span>Subtotal</span>
                      <span>₹{(preview.subtotal_paise / 100).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-zinc-400">
                      <span>Delivery fee</span>
                      <span>₹{(preview.delivery_fee_paise / 100).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-sm font-semibold text-white pt-1">
                      <span>Total</span>
                      <span>₹{(preview.total_paise / 100).toFixed(2)}</span>
                    </div>
                  </div>
                  {preview.warnings.length > 0 && (
                    <div className="p-2.5 rounded-lg bg-orange-500/10 border border-orange-500/20 text-xs text-orange-300">
                      {preview.warnings.join(" ")}
                    </div>
                  )}
                  {preview.total_paise > 200000 && (
                    <label className="flex items-start gap-2 p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs text-amber-200 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={highValueAck}
                        onChange={(e) => setHighValueAck(e.target.checked)}
                        className="mt-0.5 accent-orange-500"
                      />
                      <span>
                        I explicitly approve this high-value order totaling ₹
                        {(preview.total_paise / 100).toFixed(2)} (exceeds ₹2,000).
                      </span>
                    </label>
                  )}
                  {actionError && (
                    <div className="p-2.5 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-300">
                      {actionError}
                    </div>
                  )}
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={handleConfirmOrder}
                      disabled={placing}
                      className="px-4 py-2 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-medium"
                    >
                      {placing ? "Placing order…" : "Confirm order"}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setPreview(null);
                        setHighValueAck(false);
                        setActionError(null);
                      }}
                      className="px-4 py-2 rounded-xl bg-white/5 hover:bg-white/10 text-zinc-300 text-sm"
                    >
                      Modify
                    </button>
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {actionError && !preview && (
          <div className="px-3 sm:px-4 pt-2 bg-night">
            <p role="alert" className="max-w-3xl mx-auto rounded-lg bg-red-500/10 border border-red-500/30 p-3 text-sm text-red-300">
              {actionError}
            </p>
          </div>
        )}

        {/* Sticky Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="p-3 sm:p-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] border-t border-white/10 bg-night"
        >
          {Object.keys(activeConstraints).length > 0 && (
            <div className="max-w-3xl mx-auto flex flex-wrap gap-1.5 mb-2">
              {Object.entries(activeConstraints).map(([k, v]) => (
                <span
                  key={k}
                  className="px-2 py-0.5 rounded-full text-[11px] bg-orange-500/10 border border-orange-500/20 text-orange-300"
                >
                  {k.replace(/_paise$/, "").replace(/_/g, " ")}: {Array.isArray(v) ? v.join(", ") : k.endsWith("_paise") && typeof v === "number" ? `₹${v / 100}` : String(v)}
                </span>
              ))}
            </div>
          )}
          <div className="max-w-3xl mx-auto flex items-center gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              aria-label="Message Genie"
              placeholder="What would you like to eat?"
              disabled={streaming}
              className="flex-1 min-w-0 px-4 py-3 rounded-xl bg-surface border border-white/10 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              aria-label="Send message"
              className="p-3 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-40 text-night transition-colors"
            >
              <Send className="h-4 w-4" />
            </button>
          </div>
        </form>
      </main>

      {/* Desktop Cart Panel */}
      <aside className="hidden lg:block w-80 shrink-0 h-full">
        <CartPanel
          cart={cart}
          loading={cartLoading}
          onUpdateQty={handleUpdateQty}
          onRemoveItem={handleRemoveItem}
          onPreviewOrder={handlePreviewOrder}
        />
      </aside>

      {/* Mobile Cart Drawer */}
      {mobileCartOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex flex-col justify-end bg-black/60">
          <div className="h-[80vh] rounded-t-2xl overflow-hidden bg-surface">
            <div className="flex justify-end p-2 border-b border-white/10">
              <button
                type="button"
                onClick={() => setMobileCartOpen(false)}
                className="p-1.5 text-zinc-400 hover:text-white"
                aria-label="Close cart"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="h-[calc(80vh-44px)]">
              <CartPanel
                cart={cart}
                loading={cartLoading}
                onUpdateQty={handleUpdateQty}
                onRemoveItem={handleRemoveItem}
                onPreviewOrder={handlePreviewOrder}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
