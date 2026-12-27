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
      ? "h-12 w-12 rounded-2xl"
      : "h-9 w-9 rounded-xl";
  const textSize = size === "sm" ? "text-sm" : size === "lg" ? "text-xl" : "text-lg";

  return (
    <span className="inline-flex items-center gap-2.5 select-none">
      <img
        src="/logo-mark.svg"
        alt="Twiggy Genie"
        className={`${iconBox} shadow-[0_0_22px_-6px_rgba(255,178,36,0.65)] shrink-0`}
      />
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
