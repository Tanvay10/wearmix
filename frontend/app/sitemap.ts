import type { MetadataRoute } from 'next';

import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');

export default function sitemap(): MetadataRoute.Sitemap {
  const lastModified = new Date();

  return [
    { url: `${SITE_URL}/`, lastModified, changeFrequency: 'weekly', priority: 1 },
    { url: `${SITE_URL}/features`, lastModified, changeFrequency: 'weekly', priority: 0.95 },
    ...FEATURE_PAGES.map((page) => ({
      url: `${SITE_URL}${featurePath(page)}`,
      lastModified,
      changeFrequency: 'monthly' as const,
      priority: page.priority,
    })),
    { url: `${SITE_URL}/about`, lastModified, changeFrequency: 'monthly', priority: 0.8 },
    { url: `${SITE_URL}/signup`, lastModified, changeFrequency: 'monthly', priority: 0.7 },
    { url: `${SITE_URL}/login`, lastModified, changeFrequency: 'monthly', priority: 0.6 },
    { url: `${SITE_URL}/privacy`, lastModified, changeFrequency: 'yearly', priority: 0.4 },
    { url: `${SITE_URL}/terms`, lastModified, changeFrequency: 'yearly', priority: 0.4 },
  ];
}
