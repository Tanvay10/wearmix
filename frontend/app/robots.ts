import type { MetadataRoute } from 'next';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');

// The wildcard rule below already allows every crawler; no per-bot rules
// (and no AI tool names) are published. Public marketing and feature pages
// are written to be cited by search and answer engines generally.

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [
      {
        userAgent: '*',
        allow: '/',
        disallow: ['/api/', '/auth/', '/dashboard', '/onboarding', '/invite', '/verify-email'],
      },
    ],
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
