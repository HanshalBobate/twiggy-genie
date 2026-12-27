"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { Home, MapPin, Sparkles, UtensilsCrossed } from "lucide-react";

interface GenieDeliveryMapProps {
  status: string;
  restaurantName?: string | null;
  city?: string | null;
  etaMinutes?: number | null;
}

const ROUTE_PATH =
  "M 78 214 C 132 214, 152 146, 218 148 S 298 188, 356 154 S 432 76, 514 78 C 546 79, 560 98, 578 100";

function getRouteProgress(status: string): number {
  switch (status.toUpperCase()) {
    // Stay completely stationary at the Kitchen during all prep stages
    case "PLACED":
    case "ACCEPTED":
    case "PREPARING":
    case "READY_FOR_PICKUP":
    case "CANCELLED":
    case "REJECTED":
    case "DELIVERY_FAILED":
      return 0;
    case "OUT_FOR_DELIVERY":
      return 0.68;
    case "DELIVERED":
      return 1;
    default:
      return 0;
  }
}

function getPrepProgress(status: string): { pct: number; label: string } | null {
  switch (status.toUpperCase()) {
    case "PLACED":
      return { pct: 25, label: "Order placed" };
    case "ACCEPTED":
      return { pct: 50, label: "Accepted by kitchen" };
    case "PREPARING":
      return { pct: 75, label: "Cooking your food" };
    case "READY_FOR_PICKUP":
      return { pct: 100, label: "Ready for pickup!" };
    default:
      return null;
  }
}

export function GenieDeliveryMap({
  status,
  restaurantName,
  city,
  etaMinutes,
}: GenieDeliveryMapProps) {
  const pathRef = useRef<SVGPathElement | null>(null);
  const [totalLen, setTotalLen] = useState(640);
  const [point, setPoint] = useState({ x: 78, y: 214 });
  const upper = status.toUpperCase();
  const isTerminalFail = ["CANCELLED", "REJECTED", "DELIVERY_FAILED"].includes(upper);
  const isDelivered = upper === "DELIVERED";
  const isOutForDelivery = upper === "OUT_FOR_DELIVERY";
  const prepInfo = useMemo(() => getPrepProgress(upper), [upper]);
  const isPrepStage = prepInfo !== null;

  const baseTarget = useMemo(() => getRouteProgress(upper), [upper]);
  const [progress, setProgress] = useState(baseTarget);

  useEffect(() => {
    setProgress(baseTarget);
  }, [baseTarget]);

  // Strictly non-decreasing forward glide along the route when OUT_FOR_DELIVERY
  useEffect(() => {
    if (!isOutForDelivery) return;
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced) {
      setProgress(0.72);
      return;
    }
    let frame = 0;
    const start = performance.now();
    const startPos = 0.08;
    const endPos = 0.94;
    const durationSec = 45;
    setProgress(startPos);
    const tick = (now: number) => {
      const elapsed = Math.max(0, (now - start) / 1000);
      const t = Math.min(1, elapsed / durationSec);
      // Smooth ease-out curve: fast departure from kitchen, gentle approach near door
      const eased = 1 - Math.pow(1 - t, 2.2);
      const nextPos = startPos + (endPos - startPos) * eased;
      setProgress((prev) => Math.max(prev, nextPos));
      if (t < 1) {
        frame = requestAnimationFrame(tick);
      }
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [isOutForDelivery]);

  useEffect(() => {
    const el = pathRef.current;
    if (!el) return;
    try {
      const len = el.getTotalLength();
      if (len > 0) {
        setTotalLen(len);
        const pt = el.getPointAtLength(Math.max(0, Math.min(1, progress)) * len);
        setPoint({ x: pt.x, y: pt.y });
      }
    } catch {
      // ignore SVG measurement failure during SSR/hidden paint
    }
  }, [progress]);

  const statusHeadline = isDelivered
    ? "Arrived at your doorstep!"
    : isTerminalFail
    ? "Delivery halted at kitchen"
    : isOutForDelivery
    ? "Genie is zooming down Spice Ave with your feast!"
    : upper === "PREPARING"
    ? "Kitchen is cooking — Genie is warming up the magic lamp!"
    : upper === "READY_FOR_PICKUP"
    ? "Order packed — Genie is picking it up now!"
    : "Order confirmed — route locked in!";

  const dashOffset = Math.max(0, totalLen * (1 - Math.max(0, Math.min(1, progress))));

  return (
    <div className="rounded-2xl card-elevated overflow-hidden border border-white/10">
      <div className="px-4 sm:px-5 py-3 border-b border-white/10 flex flex-wrap items-center justify-between gap-2 bg-night/50">
        <div className="flex items-center gap-2 min-w-0">
          <span className="h-7 w-7 rounded-lg bg-orange-500/15 border border-orange-400/35 flex items-center justify-center text-orange-300 shrink-0">
            <Sparkles className="h-3.5 w-3.5" />
          </span>
          <div className="min-w-0">
            <p className="text-xs sm:text-sm font-semibold text-white truncate">
              {statusHeadline}
            </p>
            <p className="text-[11px] text-zinc-400 truncate">
              {restaurantName || "Restaurant"}
              {city ? ` · ${city}` : ""}
              {etaMinutes !== null && etaMinutes !== undefined && !isDelivered && !isTerminalFail
                ? ` · ~${etaMinutes} mins away`
                : ""}
            </p>
          </div>
        </div>
        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-medium bg-white/5 border border-white/10 text-zinc-400 shrink-0">
          Simulated Map · Demo Route
        </span>
      </div>

      <div className="relative bg-[#140c1d]">
        <svg
          viewBox="0 0 656 268"
          className="w-full h-auto block select-none"
          role="img"
          aria-label={`Simulated delivery map showing Genie traveling from ${restaurantName || "restaurant"} to your location`}
        >
          <defs>
            <linearGradient id="genieRouteGrad" x1="0%" y1="100%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#f09e0a" />
              <stop offset="55%" stopColor="#ffbd45" />
              <stop offset="100%" stopColor={isDelivered ? "#34d399" : "#ffe3a8"} />
            </linearGradient>
            <radialGradient id="genieAura" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor={isDelivered ? "rgba(52,211,153,0.48)" : "rgba(255,189,69,0.52)"} />
              <stop offset="100%" stopColor="rgba(255,189,69,0)" />
            </radialGradient>
            <linearGradient id="parkGrad" x1="0" y1="0" x2="1" y2="1">
              <stop offset="0%" stopColor="rgba(16,185,129,0.14)" />
              <stop offset="100%" stopColor="rgba(16,185,129,0.05)" />
            </linearGradient>
          </defs>

          {/* Subtle city blocks */}
          <rect x="0" y="0" width="656" height="268" fill="#140c1d" />
          <g fill="#1e1329" stroke="rgba(255,255,255,0.035)" strokeWidth="1">
            <rect x="18" y="18" width="110" height="72" rx="10" />
            <rect x="148" y="18" width="136" height="58" rx="10" />
            <rect x="304" y="18" width="140" height="76" rx="10" />
            <rect x="466" y="18" width="172" height="106" rx="12" />
            <rect x="18" y="110" width="102" height="136" rx="12" />
            <rect x="142" y="96" width="142" height="84" rx="10" />
            <rect x="306" y="114" width="138" height="132" rx="12" />
            <rect x="466" y="144" width="172" height="104" rx="12" />
            <rect x="142" y="198" width="142" height="48" rx="10" />
          </g>

          {/* Stylized park & waterway */}
          <rect x="314" y="26" width="122" height="60" rx="14" fill="url(#parkGrad)" />
          <path
            d="M 0 186 Q 110 162, 196 208 T 410 232 T 656 172"
            fill="none"
            stroke="rgba(56,189,248,0.09)"
            strokeWidth="16"
            strokeLinecap="round"
          />

          {/* Street grid lines */}
          <g stroke="rgba(255,255,255,0.075)" strokeWidth="8" strokeLinecap="round" fill="none">
            <line x1="130" y1="0" x2="130" y2="268" />
            <line x1="295" y1="0" x2="295" y2="268" />
            <line x1="455" y1="0" x2="455" y2="268" />
            <line x1="0" y1="98" x2="656" y2="98" />
            <line x1="0" y1="190" x2="656" y2="190" />
          </g>
          <g stroke="rgba(255,255,255,0.06)" strokeWidth="1" strokeDasharray="6 8">
            <line x1="130" y1="0" x2="130" y2="268" />
            <line x1="295" y1="0" x2="295" y2="268" />
            <line x1="455" y1="0" x2="455" y2="268" />
            <line x1="0" y1="98" x2="656" y2="98" />
            <line x1="0" y1="190" x2="656" y2="190" />
          </g>

          {/* Subtle street labels */}
          <g fill="rgba(211,198,218,0.34)" fontSize="9.5" fontFamily="system-ui, sans-serif">
            <text x="190" y="92">Spice Ave</text>
            <text x="348" y="60">Genie Park</text>
            <text x="502" y="138">Home Lane</text>
            <text x="30" y="182">Market Rd</text>
          </g>

          {/* Full planned route (dim dashed) */}
          <path
            ref={pathRef}
            d={ROUTE_PATH}
            fill="none"
            stroke="rgba(255,189,69,0.22)"
            strokeWidth="5"
            strokeLinecap="round"
            strokeDasharray="6 8"
          />

          {/* Completed active route (glowing amber) */}
          <path
            d={ROUTE_PATH}
            fill="none"
            stroke="url(#genieRouteGrad)"
            strokeWidth="5"
            strokeLinecap="round"
            strokeDasharray={totalLen}
            strokeDashoffset={dashOffset}
            style={{ transition: isOutForDelivery ? "none" : "stroke-dashoffset 700ms cubic-bezier(0.22,1,0.36,1)" }}
          />

          {/* Restaurant Pin */}
          <g transform="translate(78, 214)">
            <circle r="18" fill="rgba(255,178,36,0.16)" />
            <circle r="11" fill="#22172c" stroke="#ffb224" strokeWidth="2.5" />
            <circle r="3.5" fill="#ffb224" />
            <rect x="-46" y="18" width="92" height="20" rx="10" fill="#22172c" stroke="rgba(255,189,69,0.35)" />
            <text x="0" y="31.5" textAnchor="middle" fill="#ffe3a8" fontSize="9.5" fontWeight="600">
              Kitchen
            </text>
          </g>

          {/* Destination / Home Pin */}
          <g transform="translate(578, 100)">
            <circle r={isDelivered ? "22" : "18"} fill={isDelivered ? "rgba(52,211,153,0.25)" : "rgba(16,185,129,0.16)"} />
            <circle r="11" fill="#22172c" stroke="#34d399" strokeWidth="2.5" />
            <path d="M-4.5 1 L0 -4 L4.5 1 M-3 0.5 V4.5 H3 V0.5" fill="none" stroke="#34d399" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
            <rect x="-36" y="18" width="72" height="20" rx="10" fill="#22172c" stroke="rgba(52,211,153,0.4)" />
            <text x="0" y="31.5" textAnchor="middle" fill="#a7f3d0" fontSize="9.5" fontWeight="600">
              You
            </text>
          </g>

          {/* Animated Genie Rider (stationary with prep ring during PLACED/ACCEPTED/PREPARING/READY) */}
          <g
            transform={`translate(${point.x}, ${point.y})`}
            style={{
              transition: isOutForDelivery
                ? "none"
                : "transform 700ms cubic-bezier(0.22, 1, 0.36, 1)",
            }}
          >
            <circle r="28" fill="url(#genieAura)" />
            {isPrepStage && prepInfo && (() => {
              const r = 21;
              const circ = 2 * Math.PI * r;
              const offset = circ * (1 - prepInfo.pct / 100);
              const ringColor = prepInfo.pct === 100 ? "#34d399" : "#ffb224";
              return (
                <g>
                  <circle
                    r={r + 4}
                    fill="none"
                    stroke={ringColor}
                    strokeOpacity="0.28"
                    strokeWidth="2"
                    className="animate-ping"
                    style={{ transformOrigin: "center", animationDuration: "2.2s" }}
                  />
                  <circle
                    r={r}
                    fill="none"
                    stroke="rgba(255,255,255,0.12)"
                    strokeWidth="3.5"
                  />
                  <circle
                    r={r}
                    fill="none"
                    stroke={ringColor}
                    strokeWidth="3.5"
                    strokeLinecap="round"
                    strokeDasharray={circ}
                    strokeDashoffset={offset}
                    transform="rotate(-90)"
                    style={{ transition: "stroke-dashoffset 600ms cubic-bezier(0.22, 1, 0.36, 1)" }}
                  />
                  <rect
                    x="-54"
                    y="-48"
                    width="108"
                    height="19"
                    rx="9.5"
                    fill="#22172c"
                    stroke={prepInfo.pct === 100 ? "rgba(52,211,153,0.5)" : "rgba(255,189,69,0.5)"}
                  />
                  <text
                    x="0"
                    y="-35"
                    textAnchor="middle"
                    fill={prepInfo.pct === 100 ? "#a7f3d0" : "#ffe3a8"}
                    fontSize="9"
                    fontWeight="700"
                  >
                    {prepInfo.pct}% · {prepInfo.pct === 100 ? "Ready!" : upper === "PREPARING" ? "Cooking" : upper === "ACCEPTED" ? "Accepted" : "Placed"}
                  </text>
                </g>
              );
            })()}
            <g className={isTerminalFail || isPrepStage ? "" : "animate-gentle-float"}>
              {/* Magic cloud / lamp trail */}
              {!isPrepStage && (
                <ellipse cx="0" cy="14" rx="14" ry="4.5" fill="rgba(255,227,168,0.28)" />
              )}
              {/* Genie badge */}
              <circle
                r="14"
                fill={isDelivered ? "#10b981" : prepInfo?.pct === 100 ? "#34d399" : "#ffb224"}
                stroke="#170f1f"
                strokeWidth="2.5"
              />
              {/* Stylized genie turban/head + magic spark */}
              <path
                d="M-6 4 C-6 -1, -3 -3, 0 -3 C3 -3, 6 -1, 6 4 Z"
                fill="#170f1f"
              />
              <circle cx="0" cy="-6" r="3.2" fill="#170f1f" />
              <path
                d="M8 -11 L9 -8 L12 -7 L9 -6 L8 -3 L7 -6 L4 -7 L7 -8 Z"
                fill="#ffe3a8"
              />
            </g>
          </g>
        </svg>

        {/* Compact legend overlay */}
        <div className="px-4 py-2 border-t border-white/10 bg-night/75 flex flex-wrap items-center justify-between gap-2 text-[11px] text-zinc-400">
          <div className="flex flex-wrap items-center gap-4">
            <span className="inline-flex items-center gap-1.5">
              <UtensilsCrossed className="h-3 w-3 text-orange-400" />
              {restaurantName || "Kitchen"}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Home className="h-3 w-3 text-emerald-400" />
              Delivery Spot
            </span>
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3 w-3 text-orange-300" />
              {city || "Simulated City"}
            </span>
          </div>
          <span className="text-orange-200/80 font-medium">
            {isDelivered
              ? "100% Delivered"
              : isPrepStage && prepInfo
              ? `Prep: ${prepInfo.pct}% · Waiting at kitchen`
              : `${Math.round(progress * 100)}% of route`}
          </span>
        </div>
      </div>
    </div>
  );
}
