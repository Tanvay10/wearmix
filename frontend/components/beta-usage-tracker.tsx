'use client';

import { useEffect, useRef } from 'react';
import { usePathname } from 'next/navigation';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';

const TRACKED_PAGES = new Set([
  '/dashboard', '/dashboard/wardrobe', '/dashboard/suggest', '/dashboard/outfits',
  '/dashboard/pairings', '/dashboard/history', '/dashboard/analytics',
  '/dashboard/before-buy', '/dashboard/try-on', '/dashboard/settings',
]);

export function BetaUsageTracker() {
  const pathname = usePathname();
  const { status, data } = useSession();
  const lastSent = useRef('');

  useEffect(() => {
    if (status !== 'authenticated' || !data?.accessToken || !TRACKED_PAGES.has(pathname) || lastSent.current === pathname) return;
    lastSent.current = pathname;
    void api.post('/beta/events', { event_type: 'page_view', page: pathname }).catch(() => {
      lastSent.current = '';
    });
  }, [data?.accessToken, pathname, status]);

  return null;
}
