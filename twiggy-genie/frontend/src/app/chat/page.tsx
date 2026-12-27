"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Clock,
  CloudRain,
  Flame,
  History,
  Leaf,
  LogOut,
  Menu,
  MessageSquarePlus,
  Mic,
  MicOff,
  Radio,
  Send,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Square,
  Sun,
  Truck,
  User as UserIcon,
  Users,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { AnimeWokCelebration } from "@/components/AnimeWokCelebration";
import { BrandLogo } from "@/components/BrandLogo";
import { CartPanel } from "@/components/CartPanel";
import { MarkdownText } from "@/components/MarkdownText";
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
  { text: "Spicy food under ₹300.", label: "Budget & spice", icon: Flame },
  { text: "Find vegetarian meals nearby.", label: "Veg discovery", icon: Leaf },
  { text: "Kuch teekha veg dikhao 300 ke andar, moongfali nahi.", label: "Hinglish", icon: Sparkles },
  { text: "Food arriving within 30 minutes.", label: "Quick delivery", icon: Clock },
];

const GENIE_THINKING_LINES = [
  "Genie is tasting the menu before you…",
  "Sniffing out the best kitchens nearby…",
  "Checking spice levels & allergens…",
  "Counting every rupee including delivery…",
  "Asking the kitchen who's actually cooking…",
  "Rubbing the magic lamp for tasty picks…",
];

function extractAutofillSuggestion(
  messages: ChatMessage[],
  hasPreview: boolean
): string | null {
  if (hasPreview) {
    const lastAssistant = [...messages].reverse().find((m) => m.role === "assistant");
    if (lastAssistant?.content && /high[-\s]?value|2,?000/i.test(lastAssistant.content)) {
      return "Confirm high-value order";
    }
    return "Place order";
  }
  const last = messages[messages.length - 1];
  if (!last || last.role !== "assistant" || !last.content) return null;
  const text = last.content;

  // Match quoted instructions like: replying “Place order”, reply 'Confirm high-value order', type "yes"
  const quoted = /(?:reply(?:ing)?|say|type|respond|confirm)(?:\s+with|\s+by)?\s+[“"'`]([^”"'`]{1,42})[”"'`]/i.exec(text);
  if (quoted?.[1]) {
    const candidate = quoted[1].trim();
    if (candidate) return candidate;
  }
  if (/confirm high[-\s]?value order/i.test(text)) return "Confirm high-value order";
  if (/place order/i.test(text) && /confirm|reply|proceed/i.test(text)) return "Place order";
  if (/(?:reply|say|type)\s+yes\b/i.test(text)) return "Yes";
  return null;
}

interface ContextualSuggestion {
  dish_id: string;
  dish_name: string;
  restaurant_name: string;
  price_paise: number;
  reason: string;
  prompt: string;
}

interface ContextualData {
  local_time_ist: string;
  meal_label: string;
  meal_reason: string;
  suggested_prompt: string;
  weather: {
    available: boolean;
    source: string;
    condition: string | null;
    temperature_c: number | null;
    mood_note: string | null;
  };
  suggestions: ContextualSuggestion[];
}

interface VoiceTranscriptionResponse {
  text?: string;
  detail?: string;
}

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
  const [contextual, setContextual] = useState<ContextualData | null>(null);
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [voiceLang, setVoiceLang] = useState<"en-IN" | "hi-IN">("en-IN");
  const [autoSpeak, setAutoSpeak] = useState(false);
  const [speakingMsgId, setSpeakingMsgId] = useState<string | null>(null);
  const [thinkingIdx, setThinkingIdx] = useState(0);
  const [celebrationSeed, setCelebrationSeed] = useState<number | null>(null);
  const pendingOrderRedirectRef = useRef<number | null>(null);
  const [liveOrder, setLiveOrder] = useState<{
    id: number;
    status: string;
    restaurant_name?: string | null;
    estimated_delivery_minutes?: number | null;
  } | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!streaming) return;
    const timer = setInterval(() => {
      setThinkingIdx((i) => (i + 1) % GENIE_THINKING_LINES.length);
    }, 2200);
    return () => clearInterval(timer);
  }, [streaming]);

  const loadLatestActiveOrder = useCallback(async () => {
    try {
      const r = await fetch("/api/proxy/orders");
      if (!r.ok) return;
      const list = (await r.json()) as Array<{
        id: number;
        status: string;
        restaurant_id?: string | null;
        estimated_delivery_minutes?: number | null;
      }>;
      const active = list.find((o) =>
        ["PLACED", "ACCEPTED", "PREPARING", "READY_FOR_PICKUP", "OUT_FOR_DELIVERY"].includes(
          o.status.toUpperCase()
        )
      );
      if (active) {
        setLiveOrder({
          id: active.id,
          status: active.status,
          restaurant_name: active.restaurant_id,
          estimated_delivery_minutes: active.estimated_delivery_minutes,
        });
      }
    } catch {
      // ignore non-critical banner error
    }
  }, []);

  useEffect(() => {
    if (!liveOrder) return;
    const controller = new AbortController();
    async function subscribe() {
      try {
        const res = await fetch(`/api/proxy/orders/${liveOrder!.id}/stream`, {
          signal: controller.signal,
        });
        if (!res.ok || !res.body) return;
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
                const payload = JSON.parse(dataLine.slice(6));
                if (payload?.order) {
                  setLiveOrder({
                    id: payload.order.id,
                    status: payload.order.status,
                    restaurant_name: payload.restaurant?.name || payload.order.restaurant_id,
                    estimated_delivery_minutes: payload.order.estimated_delivery_minutes,
                  });
                }
              } catch {
                // ignore malformed chunk
              }
            }
          }
        }
      } catch {
        // aborted on unmount or order switch
      }
    }
    subscribe();
    return () => controller.abort();
  }, [liveOrder?.id]);

  const speakText = useCallback(
    (text: string, msgId?: string) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
      // Pressing the same message button again stops playback midway
      if (msgId && speakingMsgId === msgId) {
        window.speechSynthesis.cancel();
        setSpeakingMsgId(null);
        return;
      }
      const cleaned = text.replace(/[*_`#>~]/g, "").replace(/₹/g, "rupees ").trim();
      if (!cleaned) return;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(cleaned);
      utter.lang = voiceLang;
      utter.rate = 1.02;
      if (msgId) {
        setSpeakingMsgId(msgId);
        utter.onend = () => setSpeakingMsgId((cur) => (cur === msgId ? null : cur));
        utter.onerror = () => setSpeakingMsgId((cur) => (cur === msgId ? null : cur));
      } else {
        setSpeakingMsgId(null);
      }
      window.speechSynthesis.speak(utter);
    },
    [voiceLang, speakingMsgId]
  );

  const stopMediaTracks = useCallback(() => {
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((t) => t.stop());
      mediaStreamRef.current = null;
    }
  }, []);

  const toggleVoiceInput = useCallback(async () => {
    if (typeof window === "undefined") return;
    if (transcribing) return;

    if (listening && mediaRecorderRef.current) {
      if (mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
      setListening(false);
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
      setActionError("Microphone recording is not supported in this browser.");
      return;
    }

    setActionError(null);
    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      const name = err instanceof Error ? err.name : "";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setActionError("Microphone permission denied. Allow mic access for this site and try again.");
      } else if (name === "NotFoundError") {
        setActionError("No microphone found. Please connect a microphone and try again.");
      } else {
        setActionError("Could not access the microphone. Please check your browser settings.");
      }
      return;
    }

    mediaStreamRef.current = stream;
    audioChunksRef.current = [];
    const preferredType = MediaRecorder.isTypeSupported("audio/webm;codecs=opus")
      ? "audio/webm;codecs=opus"
      : MediaRecorder.isTypeSupported("audio/webm")
        ? "audio/webm"
        : "";
    const recorder = preferredType
      ? new MediaRecorder(stream, { mimeType: preferredType })
      : new MediaRecorder(stream);

    recorder.ondataavailable = (event) => {
      if (event.data && event.data.size > 0) {
        audioChunksRef.current.push(event.data);
      }
    };

    recorder.onstop = async () => {
      stopMediaTracks();
      mediaRecorderRef.current = null;
      setListening(false);

      const mime = recorder.mimeType || "audio/webm";
      const blob = new Blob(audioChunksRef.current, { type: mime });
      audioChunksRef.current = [];
      if (blob.size < 256) {
        setActionError("Recording was too short. Hold/speak a bit longer and try again.");
        return;
      }

      setTranscribing(true);
      try {
        const ext = mime.includes("mp4") ? "m4a" : mime.includes("ogg") ? "ogg" : "webm";
        const form = new FormData();
        form.append("audio", blob, `voice.${ext}`);
        form.append("language", voiceLang === "hi-IN" ? "hi" : "en");

        const res = await fetch("/api/proxy/voice/transcribe", {
          method: "POST",
          body: form,
        });
        const payload = (await res.json().catch(() => ({}))) as VoiceTranscriptionResponse;
        if (!res.ok) {
          setActionError(payload.detail || "Voice transcription failed. Please try again.");
          return;
        }
        const transcript = (payload.text || "").trim();
        if (!transcript) {
          setActionError("Could not hear speech clearly. Please try again.");
          return;
        }
        setInput((prev) => (prev.trim() ? `${prev.trim()} ${transcript}` : transcript));
      } catch {
        setActionError("Voice transcription request failed. Please try again.");
      } finally {
        setTranscribing(false);
      }
    };

    recorder.onerror = () => {
      stopMediaTracks();
      mediaRecorderRef.current = null;
      setListening(false);
      setActionError("Recording error occurred. Please try again.");
    };

    mediaRecorderRef.current = recorder;
    setListening(true);
    recorder.start();
  }, [listening, transcribing, voiceLang, stopMediaTracks]);

  useEffect(() => {
    return () => {
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.onstop = null;
        mediaRecorderRef.current.stop();
      }
      stopMediaTracks();
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, [stopMediaTracks]);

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
        await Promise.all([loadCart(), loadSessions(), loadLatestActiveOrder()]);
        fetch("/api/proxy/recommendations/contextual?limit=4")
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => { if (d) setContextual(d); })
          .catch(() => {});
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
            setCelebrationSeed(Date.now());
            await loadCart();
            await loadLatestActiveOrder();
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
      if (autoSpeak) {
        setMessages((prev) => {
          const last = prev.find((m) => m.id === assistantMsgId);
          if (last?.content) speakText(last.content);
          return prev;
        });
      }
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
        pendingOrderRedirectRef.current = order.id;
        setCelebrationSeed(Date.now());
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
    <div className="flex flex-col h-full bg-surface/95 border-r border-white/10 p-4">
      <div className="flex items-center justify-between mb-6">
        <Link href="/" className="hover:opacity-90 transition-opacity">
          <BrandLogo size="sm" showTagline />
        </Link>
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
        className="w-full py-2.5 px-3 rounded-xl bg-orange-500 hover:bg-orange-600 text-night text-sm font-semibold flex items-center gap-2 mb-4 transition-colors shadow-[0_8px_20px_-10px_rgba(255,178,36,0.7)]"
      >
        <MessageSquarePlus className="h-4 w-4" />
        New conversation
      </button>

      <div className="flex-1 overflow-y-auto space-y-1">
        <p className="text-[11px] uppercase tracking-wider text-zinc-500 px-2 mb-2">
          Recent Chats
        </p>
        {sessions.length === 0 ? (
          <p className="text-xs text-zinc-500 px-2 py-2">No previous conversations yet.</p>
        ) : (
          sessions.map((s) => (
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
                  ? "bg-orange-500/12 border border-orange-400/25 text-white"
                  : "text-zinc-400 hover:bg-white/5 hover:text-zinc-200 border border-transparent"
              }`}
            >
              {s.title || "Untitled conversation"}
            </button>
          ))
        )}
      </div>

      <div className="pt-4 border-t border-white/10 space-y-1">
        <Link
          href="/group"
          className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-300 hover:bg-white/5 transition-colors"
        >
          <Users className="h-4 w-4 text-orange-400" />
          Group Orders
        </Link>
        <Link
          href="/orders"
          className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-300 hover:bg-white/5 transition-colors"
        >
          <History className="h-4 w-4 text-zinc-400" />
          Order History
        </Link>
        <Link
          href="/profile"
          className="flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-300 hover:bg-white/5 transition-colors"
        >
          <span className="h-5 w-5 rounded-full bg-orange-500/20 border border-orange-400/35 text-orange-300 text-[10px] font-bold flex items-center justify-center shrink-0">
            {(user?.full_name || user?.email || "U").slice(0, 1).toUpperCase()}
          </span>
          <span className="truncate">{user?.full_name || user?.email || "Profile"}</span>
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          className="w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm text-zinc-400 hover:bg-red-500/10 hover:text-red-300 transition-colors"
        >
          <LogOut className="h-4 w-4" />
          Log out
        </button>
      </div>
    </div>
  );

  return (
    <div className="h-dvh flex flex-col lg:flex-row bg-genie-ambient overflow-hidden">
      {/* Mobile/Tablet Header */}
      <header className="lg:hidden flex items-center justify-between px-4 py-3 border-b border-white/10 bg-surface/95 backdrop-blur-md">
        <button
          type="button"
          onClick={() => setMobileNavOpen(true)}
          aria-label="Open menu"
          className="p-2 -ml-2 text-zinc-300 hover:text-white"
        >
          <Menu className="h-5 w-5" />
        </button>
        <BrandLogo size="sm" />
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
            <div className="max-w-2xl mx-auto py-4 sm:py-10 space-y-6 animate-fade-up">
              {/* Atmospheric welcome banner with food imagery */}
              <div className="relative rounded-3xl overflow-hidden border border-white/10 shadow-2xl">
                <img
                  src="/images/hero-feast.jpg"
                  alt="Indian food spread"
                  className="w-full h-36 sm:h-48 object-cover opacity-55"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-night via-night/65 to-transparent" aria-hidden="true" />
                <div className="absolute inset-x-0 bottom-0 p-5 sm:p-6">
                  <h1 className="text-2xl sm:text-4xl font-bold text-white leading-tight">
                    What are you craving today?
                  </h1>
                  <p className="text-sm text-zinc-300 mt-1.5 max-w-lg">
                    Tell Genie what you want. I&apos;ll find the right food, respect your
                    preferences, and handle the ordering.
                  </p>
                </div>
              </div>

              {user?.profile && (
                <div className="rounded-2xl card-elevated p-4 flex flex-wrap items-center gap-2 text-xs">
                  <span className="inline-flex items-center gap-1.5 text-zinc-300 font-medium mr-1">
                    <ShieldCheck className="h-4 w-4 text-emerald-400" />
                    Your saved rules
                  </span>
                  {[
                    user.profile.diet,
                    ...(user.profile.allergens || []).map((a) => `no ${a}`),
                    ...(user.profile.budget_paise ? [`budget ₹${user.profile.budget_paise / 100}`] : []),
                    ...(user.profile.city ? [user.profile.city] : []),
                  ].map((rule) => (
                    <Link
                      key={rule}
                      href="/profile"
                      className="rounded-full bg-emerald-500/10 border border-emerald-300/35 text-emerald-200 px-3 py-1 hover:bg-emerald-500/20 transition-colors"
                    >
                      {rule}
                    </Link>
                  ))}
                </div>
              )}

              {contextual && (
                <div className="rounded-2xl card-elevated p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-xs">
                      {contextual.weather.condition === "rainy" ? (
                        <CloudRain className="h-4 w-4 text-sky-300" />
                      ) : (
                        <Sun className="h-4 w-4 text-orange-300" />
                      )}
                      <span className="font-semibold text-white">
                        Picked for {contextual.meal_label}
                      </span>
                      <span className="text-zinc-500">· {contextual.local_time_ist}</span>
                    </div>
                    {contextual.weather.available && contextual.weather.temperature_c !== null && (
                      <span className="px-2.5 py-0.5 rounded-full bg-white/5 border border-white/10 text-[11px] text-zinc-300 capitalize">
                        {contextual.weather.condition} · {contextual.weather.temperature_c}°C
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-zinc-400">
                    {contextual.weather.mood_note || contextual.meal_reason}
                  </p>
                  {contextual.suggestions.length > 0 && (
                    <div className="flex flex-wrap gap-2">
                      {contextual.suggestions.slice(0, 4).map((s) => (
                        <button
                          key={s.dish_id}
                          type="button"
                          onClick={() => sendMessage(s.prompt)}
                          className="text-left px-3 py-1.5 rounded-xl bg-night/80 border border-white/10 hover:border-orange-400/40 text-xs transition-colors"
                        >
                          <span className="font-medium text-zinc-100">{s.dish_name}</span>
                          <span className="text-orange-300 ml-1.5 font-mono">
                            ₹{(s.price_paise / 100).toFixed(0)}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {SUGGESTED_PROMPTS.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.text}
                      type="button"
                      onClick={() => sendMessage(item.text)}
                      className="group text-left p-4 rounded-2xl card-elevated card-interactive flex items-start gap-3"
                    >
                      <span className="h-9 w-9 rounded-xl bg-orange-500/15 border border-orange-400/25 flex items-center justify-center text-orange-300 shrink-0">
                        <Icon className="h-4 w-4" />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[11px] uppercase tracking-wider text-zinc-500 font-medium">
                          {item.label}
                        </span>
                        <span className="block text-sm font-medium text-zinc-100 group-hover:text-orange-200 mt-0.5 transition-colors">
                          {item.text}
                        </span>
                      </span>
                    </button>
                  );
                })}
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
                    <div className="w-full space-y-1.5 pl-0 sm:pl-10">
                      {m.tool_traces.map((t, idx) => (
                        <ToolTraceCard key={`${m.id}-t-${idx}`} trace={t} />
                      ))}
                    </div>
                  )}
                  <div className={`flex items-end gap-2.5 max-w-[92%] sm:max-w-[82%] ${m.role === "user" ? "flex-row-reverse" : ""}`}>
                    {m.role === "assistant" ? (
                      <span
                        className="hidden sm:flex h-7 w-7 rounded-lg bg-orange-500/15 border border-orange-400/30 items-center justify-center text-orange-300 shrink-0 mb-0.5"
                        aria-hidden="true"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                      </span>
                    ) : (
                      <span
                        className="hidden sm:flex h-7 w-7 rounded-lg bg-white/10 border border-white/15 items-center justify-center text-zinc-300 text-[11px] font-bold shrink-0 mb-0.5"
                        aria-hidden="true"
                      >
                        <UserIcon className="h-3.5 w-3.5" />
                      </span>
                    )}
                    <div
                      className={`px-4 py-3 rounded-2xl break-words text-[15px] leading-relaxed ${
                        m.role === "user"
                          ? "rounded-br-sm bg-orange-500 text-night font-medium shadow-[0_8px_20px_-10px_rgba(255,178,36,0.55)] whitespace-pre-wrap"
                          : "rounded-bl-sm card-elevated text-zinc-100"
                      }`}
                    >
                      {m.content ? (
                        m.role === "assistant" ? (
                          <MarkdownText content={m.content} />
                        ) : (
                          m.content
                        )
                      ) : streaming && m === messages[messages.length - 1] ? (
                        <span role="status" className="inline-flex items-center gap-2 animate-pulse text-orange-200/90">
                          <Sparkles className="h-3.5 w-3.5 text-orange-400 shrink-0" />
                          {GENIE_THINKING_LINES[thinkingIdx]}
                        </span>
                      ) : (
                        "No reply received."
                      )}
                    </div>
                    {m.role === "assistant" && m.content && (
                      <button
                        type="button"
                        onClick={() => speakText(m.content, m.id)}
                        aria-label={speakingMsgId === m.id ? "Stop reading reply" : "Read reply aloud"}
                        aria-pressed={speakingMsgId === m.id}
                        title={speakingMsgId === m.id ? "Stop reading" : "Read aloud"}
                        className={`p-1.5 rounded-lg transition-colors shrink-0 mb-0.5 ${
                          speakingMsgId === m.id
                            ? "text-orange-300 bg-orange-500/15 border border-orange-400/35"
                            : "text-zinc-500 hover:text-orange-300 hover:bg-white/5"
                        }`}
                      >
                        {speakingMsgId === m.id ? (
                          <Square className="h-3.5 w-3.5 fill-current" />
                        ) : (
                          <Volume2 className="h-3.5 w-3.5" />
                        )}
                      </button>
                    )}
                  </div>
                </div>
              ))}

              {preview && (
                <div className="p-5 rounded-2xl card-elevated border border-orange-400/40 space-y-4 shadow-[0_16px_40px_-16px_rgba(255,178,36,0.28)]">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="h-8 w-8 rounded-lg bg-orange-500/15 border border-orange-400/30 flex items-center justify-center text-orange-300">
                        <ShieldCheck className="h-4 w-4" />
                      </span>
                      <div>
                        <h3 className="font-semibold text-white leading-tight">Order Confirmation</h3>
                        <p className="text-[11px] text-emerald-300">Guardrails verified on server</p>
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-orange-500/12 border border-orange-400/25 text-xs text-orange-200">
                      <Clock className="h-3 w-3" />
                      Est. {preview.estimated_delivery_minutes} mins
                    </span>
                  </div>
                  <div className="text-sm text-zinc-300 space-y-1.5 bg-night/60 rounded-xl p-3.5 border border-white/5">
                    <p className="font-semibold text-white mb-2">{preview.restaurant.name}</p>
                    {preview.items.map((it) => {
                      const lineTotalPaise =
                        typeof it.line_total_paise === "number"
                          ? it.line_total_paise
                          : it.unit_price_paise * it.quantity;
                      return (
                        <div key={it.id ?? it.dish_id} className="flex justify-between text-xs text-zinc-300">
                          <span>
                            <span className="text-orange-300 font-semibold">{it.quantity}×</span> {it.dish_name}
                          </span>
                          <span className="font-mono">₹{(lineTotalPaise / 100).toFixed(2)}</span>
                        </div>
                      );
                    })}
                  </div>
                  <div className="border-t border-dashed border-white/15 pt-3 text-xs space-y-1.5">
                    <div className="flex justify-between text-zinc-400">
                      <span>Subtotal</span>
                      <span className="font-mono">₹{(preview.subtotal_paise / 100).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-zinc-400">
                      <span>Delivery fee</span>
                      <span className="font-mono">₹{(preview.delivery_fee_paise / 100).toFixed(2)}</span>
                    </div>
                    <div className="flex justify-between text-base font-bold text-white pt-1.5">
                      <span>Total</span>
                      <span className="font-mono text-orange-300">₹{(preview.total_paise / 100).toFixed(2)}</span>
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

        {liveOrder && (
          <div className="px-3 sm:px-4 pt-2 bg-night">
            <Link
              href={`/orders/${liveOrder.id}`}
              className="max-w-3xl mx-auto rounded-xl bg-surface/95 border border-orange-400/30 hover:border-orange-400/60 px-3.5 py-2.5 flex items-center justify-between gap-3 text-xs transition-colors"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="h-7 w-7 rounded-lg bg-orange-500/15 border border-orange-400/30 flex items-center justify-center text-orange-300 shrink-0">
                  <Truck className="h-3.5 w-3.5" />
                </span>
                <div className="min-w-0">
                  <p className="font-semibold text-white truncate flex items-center gap-1.5">
                    Order #{liveOrder.id} ·{" "}
                    <span className="text-orange-300">{liveOrder.status.replace(/_/g, " ")}</span>
                    <Radio className="h-3 w-3 text-emerald-400 animate-pulse shrink-0" />
                  </p>
                  <p className="text-[11px] text-zinc-400 truncate">
                    {liveOrder.restaurant_name || "Simulated live tracking"}
                    {liveOrder.estimated_delivery_minutes ? ` · ~${liveOrder.estimated_delivery_minutes} mins` : ""}
                  </p>
                </div>
              </div>
              <span className="text-orange-300 font-medium shrink-0">Track →</span>
            </Link>
          </div>
        )}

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
          className="relative p-3 sm:p-4 pb-[max(0.75rem,env(safe-area-inset-bottom))] border-t border-white/10 bg-night"
        >
          {(() => {
            const autofillText = !streaming ? extractAutofillSuggestion(messages, Boolean(preview)) : null;
            if (!autofillText || input.trim().toLowerCase() === autofillText.toLowerCase()) {
              return null;
            }
            return (
              <div className="max-w-3xl mx-auto mb-2 flex items-center justify-end">
                <button
                  type="button"
                  onClick={() => {
                    setInput(autofillText);
                    inputRef.current?.focus();
                  }}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-orange-500/18 hover:bg-orange-500/28 border border-orange-400/50 text-orange-200 text-xs font-semibold shadow-[0_8px_20px_-8px_rgba(255,178,36,0.55)] transition-all animate-fade-up"
                >
                  <Sparkles className="h-3.5 w-3.5 text-orange-300" />
                  Autofill: “{autofillText}”
                </button>
              </div>
            );
          })()}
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
          <div className="max-w-3xl mx-auto flex items-center gap-2 mb-2 flex-wrap">
            <button
              type="button"
              onClick={() => setVoiceLang((l) => (l === "en-IN" ? "hi-IN" : "en-IN"))}
              className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-surface border border-white/10 text-zinc-300 hover:border-orange-400/40 transition-colors"
            >
              {voiceLang === "en-IN" ? "Voice: EN-IN" : "Voice: Hinglish / HI-IN"}
            </button>
            <button
              type="button"
              onClick={() => setAutoSpeak((v) => !v)}
              aria-pressed={autoSpeak}
              className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-medium border transition-colors ${
                autoSpeak
                  ? "bg-emerald-500/15 border-emerald-400/40 text-emerald-200"
                  : "bg-surface border-white/10 text-zinc-400 hover:text-zinc-200"
              }`}
            >
              {autoSpeak ? <Volume2 className="h-3 w-3" /> : <VolumeX className="h-3 w-3" />}
              {autoSpeak ? "Auto-speak ON" : "Auto-speak OFF"}
            </button>
            {listening && (
              <span className="inline-flex items-center gap-1.5 text-[11px] text-red-300 animate-pulse">
                <span className="h-1.5 w-1.5 rounded-full bg-red-400" />
                Recording… click mic to stop
              </span>
            )}
            {transcribing && (
              <span className="inline-flex items-center gap-1.5 text-[11px] text-orange-300 animate-pulse">
                <span className="h-1.5 w-1.5 rounded-full bg-orange-400" />
                Transcribing via Groq Whisper…
              </span>
            )}
          </div>
          <div className="max-w-3xl mx-auto flex items-center gap-2">
            <button
              type="button"
              onClick={toggleVoiceInput}
              disabled={streaming || transcribing}
              aria-label={listening ? "Stop voice input" : transcribing ? "Transcribing voice input" : "Start voice input"}
              className={`p-3 rounded-xl border transition-colors shrink-0 disabled:opacity-50 ${
                listening
                  ? "bg-red-500/20 border-red-400/50 text-red-300 animate-pulse"
                  : "bg-surface border-white/10 text-zinc-300 hover:text-orange-300 hover:border-orange-400/40"
              }`}
            >
              {listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
            </button>
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              aria-label="Message Genie"
              placeholder={voiceLang === "hi-IN" ? "Kya khana hai aaj? (Speak or type…)" : "What would you like to eat?"}
              disabled={streaming}
              className="flex-1 min-w-0 px-4 py-3 rounded-xl bg-surface border border-white/10 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-orange-500"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              aria-label="Send message"
              className="p-3 rounded-xl bg-orange-500 hover:bg-orange-600 disabled:opacity-40 text-night transition-colors shrink-0"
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

      {celebrationSeed !== null && (
        <AnimeWokCelebration
          seed={celebrationSeed}
          onComplete={() => {
            setCelebrationSeed(null);
            const redirectId = pendingOrderRedirectRef.current;
            if (redirectId !== null) {
              pendingOrderRedirectRef.current = null;
              router.push(`/orders/${redirectId}`);
            }
          }}
        />
      )}
    </div>
  );
}
