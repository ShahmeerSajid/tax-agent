/**
 * The frame around every page: loads the fonts (Inter for text, Outfit for
 * the "Ratios." wordmark), the shared design rules (globals.css) and the page
 * title shown in the browser tab. The tab icon is app/icon.svg, which
 * Next.js finds by itself. Each page is put where {children} is.
 */

import type { Metadata } from "next";
import { Inter, Outfit } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const outfit = Outfit({ subsets: ["latin"], weight: ["500", "700"], variable: "--font-outfit", display: "swap" });

export const metadata: Metadata = {
  title: "Ratios — Intelligence behind every taxed dollar",
  description:
    "AI-powered Canadian income tax insights, precise calculations and financial scenarios backed by official tax data.",
};

// Wraps every page in <html> and <body> with both fonts available.
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={`${inter.variable} ${outfit.variable}`}>
      <body>{children}</body>
    </html>
  );
}
