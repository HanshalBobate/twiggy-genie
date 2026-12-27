import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Twiggy Genie — AI Food Concierge",
    short_name: "Twiggy Genie",
    description:
      "MCP-native AI food delivery concierge with server-enforced dietary, allergen, and budget guardrails.",
    start_url: "/",
    display: "standalone",
    background_color: "#170f1f",
    theme_color: "#170f1f",
    icons: [
      {
        src: "/logo-mark.svg",
        sizes: "any",
        type: "image/svg+xml",
        purpose: "any",
      },
    ],
  };
}
