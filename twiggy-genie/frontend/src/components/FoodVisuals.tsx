export function EmptyCartIllustration({ className = "h-24 w-24" }: { className?: string }) {
  return (
    <svg viewBox="0 0 120 120" fill="none" className={className} aria-hidden="true">
      <circle cx="60" cy="60" r="46" fill="rgba(255,178,36,0.06)" stroke="rgba(255,255,255,0.07)" strokeDasharray="4 4" />
      <ellipse cx="60" cy="84" rx="34" ry="6" fill="rgba(7,3,12,0.45)" />
      {/* Serving cloche */}
      <path d="M28 74c0-18 14.3-32 32-32s32 14 32 32" fill="#2f213b" stroke="rgba(255,189,69,0.5)" strokeWidth="2" />
      <path d="M22 76h76" stroke="#ffd27a" strokeWidth="3" strokeLinecap="round" />
      <circle cx="60" cy="37" r="4.5" fill="#ffb224" />
      {/* Subtle steam / sparkle */}
      <path d="M46 28c0-3 2-4 2-7M60 24c0-3 2-4 2-7M74 28c0-3 2-4 2-7" stroke="rgba(255,210,122,0.55)" strokeWidth="2" strokeLinecap="round" />
      <path d="M90 36l1.5 3.5 3.5 1.5-3.5 1.5L90 46l-1.5-3.5L85 41l3.5-1.5L90 36Z" fill="#ffbd45" />
    </svg>
  );
}

export function EmptyOrdersIllustration({ className = "h-28 w-28" }: { className?: string }) {
  return (
    <svg viewBox="0 0 140 120" fill="none" className={className} aria-hidden="true">
      <circle cx="70" cy="60" r="48" fill="rgba(255,178,36,0.06)" stroke="rgba(255,255,255,0.07)" />
      {/* Receipt / bag silhouette */}
      <rect x="44" y="34" width="52" height="58" rx="10" fill="#2f213b" stroke="rgba(255,189,69,0.45)" strokeWidth="2" />
      <path d="M58 34v-4a12 12 0 0 1 24 0v4" stroke="#ffd27a" strokeWidth="2.2" strokeLinecap="round" />
      <rect x="54" y="52" width="32" height="4" rx="2" fill="rgba(255,227,168,0.45)" />
      <rect x="54" y="63" width="22" height="4" rx="2" fill="rgba(255,255,255,0.18)" />
      <rect x="54" y="74" width="28" height="4" rx="2" fill="rgba(52,211,153,0.4)" />
      <path d="M104 34l2 4.5 4.5 2-4.5 2-2 4.5-2-4.5-4.5-2 4.5-2 2-4.5Z" fill="#ffb224" />
      <circle cx="34" cy="48" r="3" fill="rgba(52,211,153,0.6)" />
    </svg>
  );
}

export function EmptyTraceIllustration({ className = "h-20 w-20" }: { className?: string }) {
  return (
    <svg viewBox="0 0 96 96" fill="none" className={className} aria-hidden="true">
      <circle cx="48" cy="48" r="36" stroke="rgba(255,255,255,0.08)" strokeDasharray="3 4" />
      <circle cx="48" cy="48" r="24" stroke="rgba(255,189,69,0.22)" />
      <circle cx="48" cy="48" r="10" fill="rgba(255,178,36,0.18)" stroke="#ffb224" strokeWidth="1.5" />
      <path d="M48 48l18-14" stroke="#ffd27a" strokeWidth="2" strokeLinecap="round" />
      <circle cx="66" cy="34" r="3" fill="#34d399" />
    </svg>
  );
}
