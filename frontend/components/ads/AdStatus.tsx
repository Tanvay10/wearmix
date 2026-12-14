'use client';

import { useEffect, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';

/**
 * Honest processing status: the message rotates by elapsed time and the
 * spinner is indeterminate — never a fabricated percentage.
 */
export function AdStatus({ startedAt }: { startedAt: number }) {
  const t = useTranslations('common.ads');
  const [now, setNow] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const elapsedMs = Math.max(0, now - startedAt);
  const message =
    elapsedMs < 5000
      ? t('analysing')
      : elapsedMs < 15000
        ? t('identifying')
        : elapsedMs < 30000
          ? t('understanding')
          : t('takingLonger');

  return (
    <div
      role="status"
      aria-live="polite"
      className="pointer-events-none fixed inset-x-0 bottom-24 z-[80] flex justify-center px-4"
    >
      <div className="inline-flex items-center gap-2.5 rounded-full border border-border/70 bg-card/90 px-4 py-2.5 text-sm font-medium shadow-sm backdrop-blur-sm">
        <Loader2 className="h-4 w-4 animate-spin text-primary" aria-hidden="true" />
        <span>{message}</span>
      </div>
    </div>
  );
}
