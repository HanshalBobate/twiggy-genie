export function BrandLogo({
  size = "md",
  showTagline = false,
}: {
  size?: "sm" | "md" | "lg";
  showTagline?: boolean;
}) {
  const iconBox =
    size === "sm"
      ? "h-8 w-8 rounded-xl"
      : size === "lg"
      ? "h-11 w-11 rounded-2xl"
      : "h-9 w-9 rounded-xl";
  const svgSize = size === "sm" ? "h-4 w-4" : size === "lg" ? "h-6 w-6" : "h-5 w-5";
  const textSize = size === "sm" ? "text-sm" : size === "lg" ? "text-xl" : "text-lg";

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <span
        className={`${iconBox} bg-gradient-to-br from-orange-400/25 via-orange-500/15 to-amber-500/10 border border-orange-400/35 shadow-[0_0_20px_-6px_rgba(255,178,36,0.55)] flex items-center justify-center shrink-0`}
        aria-hidden="true"
      >
        <svg viewBox="0 0 24 24" fill="none" className={svgSize}>
          {/* Minimalist cloche / magic lamp silhouette with rising spark */}
          <path
            d="M12 3.2l.9 2.3 2.3.9-2.3.9-.9 2.3-.9-2.3-2.3-.9 2.3-.9.9-2.3Z"
            fill="#ffd27a"
          />
          <path
            d="M5 17a7 7 0 0 1 14 0"
            stroke="#ffb224"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <path
            d="M3.5 17.5h17"
            stroke="#ffe3a8"
            strokeWidth="2"
            strokeLinecap="round"
          />
          <circle cx="12" cy="10" r="1.2" fill="#ffb224" />
        </svg>
      </span>
      <span className="flex flex-col leading-tight">
        <span className={`font-bold tracking-tight text-white ${textSize}`}>
          Twiggy <span className="text-orange-400">Genie</span>
        </span>
        {showTagline && (
          <span className="text-[11px] font-medium text-zinc-400">
            AI Food Concierge · MCP
          </span>
        )}
      </span>
    </span>
  );
}
