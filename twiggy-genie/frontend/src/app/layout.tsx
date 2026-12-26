import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Twiggy Genie — Your food. Your rules. Your Genie.",
  description: "AI-powered personal food concierge and ordering platform.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body className={`${inter.className} min-h-screen bg-[#0b0c10] text-zinc-100 antialiased`}>
        {children}
      </body>
    </html>
  );
}
