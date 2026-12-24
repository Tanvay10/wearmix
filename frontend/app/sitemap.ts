import type { MetadataRoute } from 'next';

import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';
import { STYLE_GUIDES, styleGuidePath } from '@/lib/seo/style-guides';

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
    { url: `${SITE_URL}/style-guides`, lastModified, changeFrequency: 'weekly', priority: 0.9 },
    ...STYLE_GUIDES.map((guide) => ({
      url: `${SITE_URL}${styleGuidePath(guide)}`,
      lastModified,
      changeFrequency: 'monthly' as const,
      priority: 0.8,
    })),
    { url: `${SITE_URL}/about`, lastModified, changeFrequency: 'monthly', priority: 0.8 },
    { url: `${SITE_URL}/privacy`, lastModified, changeFrequency: 'yearly', priority: 0.4 },
    { url: `${SITE_URL}/terms`, lastModified, changeFrequency: 'yearly', priority: 0.4 },
  ];
}
