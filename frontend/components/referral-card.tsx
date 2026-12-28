'use client';

import { useState } from 'react';
import { useTranslations } from 'next-intl';
import { Check, Copy, Share2, Users } from 'lucide-react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Skeleton } from '@/components/ui/skeleton';
import { useReferralStats } from '@/lib/hooks/use-scan-credits';
import { cn } from '@/lib/utils';

const STATUS_CLASS: Record<string, string> = {
  invited: 'bg-muted text-muted-foreground',
  joined: 'bg-primary/10 text-primary',
  rewarded: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400',
};

export function ReferralCard() {
  const t = useTranslations('dashboard');
  const { data: stats, isLoading } = useReferralStats();
  const [copied, setCopied] = useState(false);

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

  if (!stats) return null;

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(stats.link);
      setCopied(true);
      toast.success(t('referral.copied'));
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error(t('referral.copyFailed'));
    }
  };

  const shareLink = async () => {
    if (navigator.share) {
      try {
        await navigator.share({ title: t('referral.title'), url: stats.link });
        return;
      } catch {
        // User dismissed the share sheet; fall through silently.
        return;
      }
    }
    void copyLink();
  };

  const progress = Math.min(100, Math.round((stats.successful_this_month / stats.monthly_limit) * 100));
  // Pending = attributed friends who have not triggered the reward yet: signed up
  // but not verified ("invited"), or verified but no first successful scan ("joined").
  const pendingCount = stats.history.filter((entry) => entry.status !== 'rewarded').length;

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 font-serif text-xl tracking-tight">
          <Users className="h-5 w-5 text-primary" aria-hidden="true" />
          {t('referral.title')}
        </CardTitle>
        <p className="text-sm text-muted-foreground">{t('referral.subtitle')}</p>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="flex flex-wrap gap-2">
          <Input readOnly value={stats.link} onFocus={(event) => event.target.select()} aria-label={t('referral.yourLink')} className="min-w-0 flex-1" />
          <Button type="button" variant="outline" size="sm" onClick={copyLink} className="gap-1.5">
            {copied ? <Check className="h-3.5 w-3.5" aria-hidden="true" /> : <Copy className="h-3.5 w-3.5" aria-hidden="true" />}
            {copied ? t('referral.copied') : t('referral.copyLink')}
          </Button>
          <Button type="button" variant="outline" size="sm" onClick={shareLink} className="gap-1.5">
            <Share2 className="h-3.5 w-3.5" aria-hidden="true" />
            {t('referral.share')}
          </Button>
        </div>

        <div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">
              {t('referral.successfulThisMonth', { count: stats.successful_this_month, limit: stats.monthly_limit })}
              {pendingCount > 0 && (
                <span className="ml-2 rounded-full bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
                  {t('referral.pendingCount', { count: pendingCount })}
                </span>
              )}
            </span>
            <span className="font-medium">
              {t('referral.totalEarned', { count: stats.total_scans_earned })}
            </span>
          </div>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={stats.successful_this_month} aria-valuemin={0} aria-valuemax={stats.monthly_limit}>
            <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${progress}%` }} />
          </div>
        </div>

        {stats.history.length > 0 ? (
          <ul className="divide-y">
            {stats.history.map((entry) => (
              <li key={entry.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <span className="min-w-0 truncate font-medium">{entry.name}</span>
                <span className={cn('shrink-0 rounded-full px-2.5 py-1 text-[11px] font-medium', STATUS_CLASS[entry.status])}>
                  {entry.status === 'rewarded'
                    ? t('referral.statusRewarded')
                    : entry.status === 'joined'
                      ? t('referral.statusJoined')
                      : t('referral.statusInvited')}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">{t('referral.noReferrals')}</p>
        )}
      </CardContent>
    </Card>
  );
}
