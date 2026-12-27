"use client";

import { useEffect, useMemo } from "react";

type VeggieKind = "carrot" | "bell_pepper" | "broccoli" | "onion" | "chili" | "mushroom";

const VEGGIES: VeggieKind[] = [
  "carrot",
  "bell_pepper",
  "broccoli",
  "onion",
  "chili",
  "mushroom",
];

function VeggieIcon({ kind }: { kind: VeggieKind }) {
  switch (kind) {
    case "carrot":
      return (
        <g>
          <circle r="22" fill="#ff7a18" stroke="#1b0f22" strokeWidth="4" />
          <circle r="13" fill="#ffb347" />
          <circle r="6" fill="#ff8f3a" />
          <path d="M-8 -8 L8 8 M8 -8 L-8 8" stroke="#ff7a18" strokeWidth="2.5" strokeLinecap="round" />
        </g>
      );
    case "bell_pepper":
      return (
        <g>
          <path
            d="M0 -22 C14 -24, 24 -12, 20 2 C24 14, 12 24, 0 20 C-12 24, -24 14, -20 2 C-24 -12, -14 -24, 0 -22 Z"
            fill="#22c55e"
            stroke="#1b0f22"
            strokeWidth="4"
          />
          <circle r="8" fill="#170f1f" stroke="#86efac" strokeWidth="2.5" />
        </g>
      );
    case "broccoli":
      return (
        <g>
          <rect x="-6" y="4" width="12" height="18" rx="4" fill="#84cc16" stroke="#1b0f22" strokeWidth="3.5" />
          <circle cx="-11" cy="-2" r="11" fill="#16a34a" stroke="#1b0f22" strokeWidth="3.5" />
          <circle cx="11" cy="-2" r="11" fill="#16a34a" stroke="#1b0f22" strokeWidth="3.5" />
          <circle cx="0" cy="-10" r="13" fill="#22c55e" stroke="#1b0f22" strokeWidth="3.5" />
          <circle cx="-4" cy="-13" r="3" fill="#bbf7d0" />
        </g>
      );
    case "onion":
      return (
        <g>
          <circle r="21" fill="#c084fc" stroke="#1b0f22" strokeWidth="4" />
          <circle r="15" fill="#f5e9ff" stroke="#a855f7" strokeWidth="3" />
          <circle r="9" fill="#e9d5ff" stroke="#9333ea" strokeWidth="2.5" />
          <circle r="3.5" fill="#f5e9ff" />
        </g>
      );
    case "chili":
      return (
        <g transform="rotate(-20)">
          <path
            d="M-20 8 C-8 14, 14 10, 22 -8 C12 -4, -4 -4, -18 2 Z"
            fill="#ef4444"
            stroke="#1b0f22"
            strokeWidth="4"
            strokeLinejoin="round"
          />
          <path d="M-20 4 C-24 0, -26 -6, -22 -10" fill="none" stroke="#22c55e" strokeWidth="4" strokeLinecap="round" />
          <path d="M-6 2 Q4 2, 12 -4" fill="none" stroke="#fca5a5" strokeWidth="2.5" strokeLinecap="round" />
        </g>
      );
    case "mushroom":
      return (
        <g>
          <rect x="-8" y="2" width="16" height="19" rx="5" fill="#f5e6d3" stroke="#1b0f22" strokeWidth="3.5" />
          <path
            d="M-24 4 C-24 -16, 24 -16, 24 4 Z"
            fill="#b08968"
            stroke="#1b0f22"
            strokeWidth="4"
          />
          <ellipse cx="-8" cy="-5" rx="4" ry="2.5" fill="#ede0d4" />
          <ellipse cx="9" cy="-4" rx="3" ry="2" fill="#ede0d4" />
        </g>
      );
  }
}

export function AnimeWokCelebration({
  seed,
  onComplete,
}: {
  seed: number;
  onComplete: () => void;
}) {
  const veggie = useMemo(
    () => VEGGIES[Math.abs(seed) % VEGGIES.length],
    [seed]
  );

  useEffect(() => {
    const prefersReduced =
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    const ms = prefersReduced ? 450 : 5000; // 5s total with 0.25s fade-in and 0.25s fade-out
    const timer = setTimeout(onComplete, ms);
    return () => clearTimeout(timer);
  }, [onComplete]);

  return (
    <div
      className="fixed inset-0 z-[100] pointer-events-none flex items-center justify-center overflow-hidden bg-night/35 backdrop-blur-[2px] animate-wok-backdrop"
      role="status"
      aria-live="polite"
      aria-label="Order placed! Cooking celebration animation"
    >
      {/* Subtle anime speed lines radiating behind the wok */}
      <svg
        viewBox="0 0 800 600"
        className="w-full h-full max-w-4xl max-h-[85vh] overflow-visible"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="wokMetal" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#6b7280" />
            <stop offset="45%" stopColor="#374151" />
            <stop offset="100%" stopColor="#111827" />
          </linearGradient>
          <linearGradient id="wokWood" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="#b45309" />
            <stop offset="100%" stopColor="#78350f" />
          </linearGradient>
          <linearGradient id="animeSkin" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#ffe1c4" />
            <stop offset="100%" stopColor="#f3b68d" />
          </linearGradient>
          <linearGradient id="wokFlame" x1="0%" y1="100%" x2="0%" y2="0%">
            <stop offset="0%" stopColor="#ef4444" />
            <stop offset="55%" stopColor="#f59e0b" />
            <stop offset="100%" stopColor="#fef08a" />
          </linearGradient>
        </defs>

        {/* Speed burst lines */}
        <g className="animate-wok-burst" stroke="#ffe3a8" strokeLinecap="round" opacity="0.85">
          <line x1="250" y1="210" x2="210" y2="170" strokeWidth="5" />
          <line x1="550" y1="210" x2="590" y2="170" strokeWidth="5" />
          <line x1="400" y1="165" x2="400" y2="120" strokeWidth="6" />
          <line x1="310" y1="175" x2="285" y2="138" strokeWidth="4" />
          <line x1="490" y1="175" x2="515" y2="138" strokeWidth="4" />
        </g>

        {/* Anime Hand entering from TOP-RIGHT */}
        <g className="animate-anime-hand">
          {/* Forearm / chef sleeve */}
          <path
            d="M 555 -20 L 790 -130 L 840 -25 L 605 85 Z"
            fill="#f6f0f8"
            stroke="#1b0f22"
            strokeWidth="6"
            strokeLinejoin="round"
          />
          <path
            d="M 565 -12 L 605 76 L 575 90 L 535 2 Z"
            fill="#ffbd45"
            stroke="#1b0f22"
            strokeWidth="5"
          />
          {/* Stylized anime hand pinching down */}
          <path
            d="M 548 18 C 510 34, 468 58, 438 92 C 422 110, 405 130, 412 146 C 420 160, 438 156, 452 140 C 446 154, 458 164, 474 150 C 482 144, 492 132, 502 124 C 526 106, 558 84, 580 68 Z"
            fill="url(#animeSkin)"
            stroke="#1b0f22"
            strokeWidth="5.5"
            strokeLinejoin="round"
          />
          {/* Thumb */}
          <path
            d="M 456 80 C 430 96, 404 114, 398 128 C 394 140, 408 148, 424 134 C 440 120, 458 106, 474 96"
            fill="url(#animeSkin)"
            stroke="#1b0f22"
            strokeWidth="5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          {/* Cel-shade highlight */}
          <path
            d="M 515 48 C 488 64, 462 84, 446 102"
            fill="none"
            stroke="#fff7ed"
            strokeWidth="4"
            strokeLinecap="round"
            opacity="0.7"
          />
        </g>

        {/* Random Chopped Veggie dropped by hand and tossed by wok */}
        <g className="animate-anime-veggie">
          <g transform="translate(400, 145)">
            <VeggieIcon kind={veggie} />
          </g>
        </g>

        {/* Anime Wok entering from BOTTOM-LEFT */}
        <g className="animate-anime-wok">
          {/* Fiery rim glow during toss */}
          <g className="animate-wok-flame">
            <path
              d="M 285 330 C 275 280, 315 268, 330 298 C 345 250, 395 235, 410 282 C 425 252, 468 258, 474 300 C 495 274, 520 298, 508 334 Z"
              fill="url(#wokFlame)"
              stroke="#1b0f22"
              strokeWidth="4"
              strokeLinejoin="round"
            />
          </g>

          {/* Wooden handle angled bottom-left */}
          <path
            d="M 262 365 L 65 452 C 50 459, 54 485, 75 480 L 278 400 Z"
            fill="url(#wokWood)"
            stroke="#1b0f22"
            strokeWidth="6"
            strokeLinejoin="round"
          />
          {/* Metal ferrule */}
          <path
            d="M 250 368 L 276 357 L 288 395 L 262 406 Z"
            fill="#9ca3af"
            stroke="#1b0f22"
            strokeWidth="5"
          />
          {/* Wok body */}
          <path
            d="M 258 336 C 258 438, 542 438, 542 336 Z"
            fill="url(#wokMetal)"
            stroke="#1b0f22"
            strokeWidth="7"
            strokeLinejoin="round"
          />
          {/* Wok glossy rim */}
          <ellipse
            cx="400"
            cy="336"
            rx="142"
            ry="24"
            fill="#1f2937"
            stroke="#1b0f22"
            strokeWidth="7"
          />
          <ellipse
            cx="400"
            cy="336"
            rx="126"
            ry="15"
            fill="#111827"
            stroke="#6b7280"
            strokeWidth="2.5"
            opacity="0.7"
          />
          {/* Anime shine streak on wok belly */}
          <path
            d="M 305 376 C 325 404, 372 414, 412 412"
            fill="none"
            stroke="#e5e7eb"
            strokeWidth="7"
            strokeLinecap="round"
            opacity="0.55"
          />
          <circle cx="436" cy="408" r="4" fill="#e5e7eb" opacity="0.6" />
        </g>

        {/* Steam puffs & order placed pop */}
        <g className="animate-wok-label">
          <rect
            x="290"
            y="456"
            width="220"
            height="48"
            rx="24"
            fill="#ffb224"
            stroke="#1b0f22"
            strokeWidth="5"
          />
          <text
            x="400"
            y="488"
            textAnchor="middle"
            fill="#170f1f"
            fontSize="22"
            fontWeight="900"
            letterSpacing="0.04em"
          >
            ORDER PLACED!
          </text>
        </g>
      </svg>
    </div>
  );
}
