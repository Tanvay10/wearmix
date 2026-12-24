const createNextIntlPlugin = require('next-intl/plugin');

/** @type {import('next').NextConfig} */
const nextConfig = {
  output: 'standalone',
  // Keep dev output separate from the production `.next` build: sharing one
  // directory lets `next dev` and `next build` overwrite each other's chunks.
  distDir: process.env.NEXT_DIST_DIR ?? '.next',
  experimental: {
    instrumentationHook: true,
    // Disable automatic static optimization for pages using client-side context
    missingSuspenseWithCSRBailout: false,
  },
  images: {
    unoptimized: true,
  },
  // Skip type checking and linting during build (already done in CI)
  typescript: {
    ignoreBuildErrors: true,
  },
  eslint: {
    ignoreDuringBuilds: true,
  },
  // /api/v1/* is proxied by app/api/v1/[...path]/route.ts rather than a rewrite here, because
  // rewrites() is serialized into routes-manifest.json at build time and so cannot honor a
  // runtime BACKEND_URL in the prebuilt image.
  // Root-level outfit searches redirect to the canonical /features pages
  // (existing URLs are preserved; these aliases exist only for search
  // engines and shared links that guess the shorter URL).
  async redirects() {
    const aliases = [
      ['/outfit-ideas', '/features'],
      ['/date-outfit-ideas', '/features/date-outfit-ideas'],
      ['/office-outfit-ideas', '/features/office-outfit-ideas'],
      ['/mens-outfit-ideas', '/features/mens-outfit-ideas'],
      ['/womens-outfit-ideas', '/features/womens-outfit-ideas'],
      ['/wedding-guest-outfits', '/features/wedding-guest-outfit-ideas'],
      ['/pinterest-outfit-ideas', '/features/pinterest-outfit-ideas'],
      ['/ai-outfit-suggestions', '/features/ai-outfit-suggestions'],
      ['/virtual-try-on', '/features/virtual-try-on'],
      ['/digital-wardrobe', '/features/digital-wardrobe'],
      ['/outfit-planner', '/features/outfit-planner'],
      ['/casual-outfit-ideas', '/features/casual-outfit-ideas'],
      ['/style-guide', '/style-guides'],
    ];
    return aliases.map(([source, destination]) => ({ source, destination, permanent: true }));
  },
};

const withNextIntl = createNextIntlPlugin();
module.exports = withNextIntl(nextConfig);
