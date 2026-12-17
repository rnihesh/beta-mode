import type { Metadata, Viewport } from "next";
import { Mukta, Yatra_One } from "next/font/google";
import type { ReactNode } from "react";
import { THEME_SCRIPT } from "@/lib/theme";
import "./globals.css";

const sign = Yatra_One({ weight: "400", subsets: ["latin", "devanagari"], variable: "--font-yatra" });
const text = Mukta({ weight: ["400", "600", "700"], subsets: ["latin", "devanagari"], variable: "--font-mukta" });

export const metadata: Metadata = {
  title: { default: "Beta Mode", template: "%s | Beta Mode" },
  description: "Listens to a suspicious phone call beside your parents, warns them out loud and tells you.",
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${sign.variable} ${text.variable}`} suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} /></head>
      <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
