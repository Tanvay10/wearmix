'use client';

import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { ScanLine, Users } from 'lucide-react';
import Link from 'next/link';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { useScanAllowance } from '@/lib/hooks/use-scan-credits';

/** Ticks every 30s while active so the reset countdown stays fresh without re-rendering always. */
function useNow(active: boolean) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!active) return;
    const id = window.setInterval(() => setNow(Date.now()), 30_000);
    return () => window.clearInterval(id);
  }, [active]);
  return now;
}

export function ScanCreditCard() {
  const t = useTranslations('dashboard');
  const { data: allowance, isLoading } = useScanAllowance();
  const resetAt = allowance?.next_reset_at ? new Date(allowance.next_reset_at) : null;
  const now = useNow(resetAt !== null);

  if (isLoading) {
    return (
      <Card>
        <CardContent className="space-y-3 py-6">
          <Skeleton className="h-5 w-48" />
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-4 w-40" />
        </CardContent>
      </Card>
    );
  }

  if (!allowance) return null;

  const exhausted = allowance.total_available === 0;
  // A brand-new cycle after at least one scan in an earlier cycle: the allowance
  // expired and refreshed, so say so instead of showing a silent "4 of 4".
  const refreshed =
    allowance.weekly_remaining === allowance.weekly_total &&
    allowance.weekly_total > 0 &&
    allowance.last_free_scan_at != null &&
    allowance.cycle_start != null &&
    new Date(allowance.last_free_scan_at) < new Date(allowance.cycle_start);

  let countdown: string | null = null;
  if (resetAt) {
    const diffMs = resetAt.getTime() - now;
    if (diffMs <= 0) {
      countdown = t('scanCredit.resetsSoon');
    } else {
      const minutes = Math.floor(diffMs / 60_000);
      const days = Math.floor(minutes / 1440);
      const hours = Math.floor((minutes % 1440) / 60);
      const mins = minutes % 60;
      if (days > 0) countdown = t('scanCredit.resetsInDays', { days, hours });
      else if (hours > 0) countdown = t('scanCredit.resetsInHours', { hours, minutes: mins });
      else countdown = t('scanCredit.resetsInMinutes', { minutes: mins });
    }
  }

  return (
    <Card className={exhausted ? 'border-amber-300/60 dark:border-amber-500/40' : undefined}>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 font-serif text-xl tracking-tight">
          <ScanLine className="h-5 w-5 text-primary" aria-hidden="true" />
          {t('scanCredit.title')}
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">{t('scanCredit.weeklyScans')}</span>
            <span className="font-medium">
              {t('scanCredit.weeklyRemaining', {
                remaining: allowance.weekly_remaining,
                total: allowance.weekly_total,
              })}
            </span>
          </div>
          <div
            className="mt-2 h-2 overflow-hidden rounded-full bg-muted"
            role="progressbar"
            aria-valuenow={allowance.weekly_remaining}
            aria-valuemin={0}
            aria-valuemax={allowance.weekly_total}
          >
            <div
              className="h-full rounded-full bg-primary transition-all duration-500"
              style={{ width: `${(allowance.weekly_remaining / Math.max(1, allowance.weekly_total)) * 100}%` }}
            />
          </div>
        </div>

        <div className="flex items-center justify-between text-sm">
          <span className="text-muted-foreground flex items-center gap-1.5">
            <Users className="h-3.5 w-3.5" aria-hidden="true" />
            {t('scanCredit.referralCredits')}
          </span>
          <span className="font-medium">{allowance.referral_balance}</span>
        </div>

        {refreshed && (
          <p className="rounded-lg bg-emerald-50 px-3 py-2 text-sm font-medium text-emerald-700 dark:bg-emerald-950/30 dark:text-emerald-300">
            {t('scanCredit.refreshed', { total: allowance.weekly_total })}
          </p>
        )}

        {exhausted ? (
          <div className="space-y-2">
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-sm font-medium text-amber-800 dark:bg-amber-950/30 dark:text-amber-200">
              {t('scanCredit.noCredits')}
            </p>
            {countdown && <p className="text-xs text-muted-foreground">{countdown}</p>}
            <Button asChild size="sm" variant="outline" className="gap-1.5">
              <Link href="/dashboard#referral">
                <Users className="h-3.5 w-3.5" aria-hidden="true" />
                {t('referral.inviteCta')}
              </Link>
            </Button>
          </div>
        ) : (
          <div className="flex items-center justify-between gap-2">
            {countdown && <p className="text-xs text-muted-foreground">{countdown}</p>}
            <Button asChild size="sm" className="gap-1.5">
              <Link href="/dashboard/scan">{t('scanCredit.scanNow')}</Link>
            </Button>
          </div>
        )}
      </CardContent>
    </Card>
  );
}