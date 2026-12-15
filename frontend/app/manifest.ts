import type { MetadataRoute } from 'next';

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: 'Wearmix — Your Style, Considered',
    short_name: 'Wearmix',
    description: 'Your wardrobe and personal style, thoughtfully organized.',
    start_url: '/dashboard',
    display: 'standalone',
    background_color: '#faf9f6',
    theme_color: '#f5f2fb',
    icons: [
      { src: '/logo.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any' },
      { src: '/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
      { src: '/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
    ],
  };
}
