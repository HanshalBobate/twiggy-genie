import type { Metadata, Viewport } from "next";
import { Bricolage_Grotesque, Figtree } from "next/font/google";
import "./globals.css";

const display = Bricolage_Grotesque({ subsets: ["latin"], variable: "--font-display" });
const body = Figtree({ subsets: ["latin"], variable: "--font-body" });

export const viewport: Viewport = {
  themeColor: "#170f1f",
  colorScheme: "dark",
};

export const metadata: Metadata = {
  title: {
    default: "Twiggy Genie — Your food. Your rules. Your Genie.",
    template: "%s · Twiggy Genie",
  },
  description:
    "MCP-native AI food concierge with server-enforced dietary, allergen, and budget guardrails, live simulated tracking, and Hinglish voice ordering.",
  applicationName: "Twiggy Genie",
  icons: {
    icon: [
      { url: "/logo-mark.svg", type: "image/svg+xml" },
    ],
    shortcut: "/logo-mark.svg",
    apple: "/logo-mark.svg",
  },
  openGraph: {
    title: "Twiggy Genie — AI Food Concierge",
    description:
      "Order food safely with AI. Deterministic diet, allergen, and budget guardrails powered by MCP.",
    type: "website",
    siteName: "Twiggy Genie",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`dark ${display.variable} ${body.variable}`}>
      <body className={`min-h-dvh bg-night text-zinc-100 antialiased`}>
        {children}
      </body>
    </html>
  );
}
