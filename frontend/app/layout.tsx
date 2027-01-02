/**
 * The frame around every page: loads the Inter font, the shared design rules
 * (globals.css) and the page title shown in the browser tab. Each page is put
 * where {children} is.
 */

import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });

export const metadata: Metadata = {
  title: "Ratios — Canadian Income Tax Intelligence",
  description:
    "Understand your Canadian income taxes with AI-powered answers backed by official tax rules and precise calculations.",
};

// Wraps every page in <html> and <body> with the Inter font applied.
export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={inter.variable}>
      <body>{children}</body>
    </html>
  );
}
