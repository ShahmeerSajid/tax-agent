/**
 * Next.js settings for the Ratios website. Everything that was here before
 * is kept as it was; the only addition is devIndicators: false, which hides
 * the round "N" developer button that Next.js shows in the bottom-left corner
 * while you run `npm run dev`. Build and runtime errors still appear on
 * screen if something breaks.
 */

import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  devIndicators: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
