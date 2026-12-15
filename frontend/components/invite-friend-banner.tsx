'use client';

import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Sparkles, Users, X } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { InviteFriendsModal } from '@/components/invite-friends-modal';
import { api } from '@/lib/api';

interface ReferralStatus {
  code: string;
  link: string;
  friends_invited: number;
  ai_uses_used: number;
  ai_uses_allowance: number | null;
  ai_uses_remaining: number | null;
  unlimited: boolean;
}

const DISMISSED_KEY = 'wearmix:invite-banner-dismissed';

/**
 * Home banner while AI use is still locked behind the first friend invite:
 * one free AI use, then invite 1 person (who signs up and verifies) to
 * unlock everything. Dismissal lasts for the session.
 */
export function InviteFriendBanner() {
  const t = useTranslations('dashboard.inviteBanner');
  const [inviteOpen, setInviteOpen] = useState(false);
  const [dismissed, setDismissed] = useState(() => {
    try {
      return sessionStorage.getItem(DISMISSED_KEY) === '1';
    } catch {
      return false;
    }
  });
  const { data } = useQuery({
    queryKey: ['auth-referral'],
    queryFn: () => api.get<ReferralStatus>('/auth/referral'),
    staleTime: 60_000,
    retry: false,
  });

  if (dismissed || !data || data.friends_invited > 0 || data.unlimited) {
    return null;
  }

  const dismiss = () => {
    try {
      sessionStorage.setItem(DISMISSED_KEY, '1');
    } catch {
      // Storage may be unavailable; hiding for this render is enough.
    }
    setDismissed(true);
  };

  return (
    <section
      aria-label={t('title')}
      className="relative overflow-hidden rounded-3xl border border-primary/25 bg-[linear-gradient(118deg,hsl(var(--primary)/0.14),hsl(var(--muted)/0.5))] p-5 sm:p-6"
    >
      <button
        type="button"
        onClick={dismiss}
        aria-label={t('dismiss')}
        className="absolute right-3 top-3 flex h-9 w-9 items-center justify-center rounded-full text-muted-foreground transition-colors hover:bg-background/70 hover:text-foreground"
      >
        <X className="h-4 w-4" />
      </button>
      <div className="flex flex-col gap-4 pr-10 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/15 text-primary">
            <Users className="h-5 w-5" />
          </span>
          <div className="space-y-1">
            <h2 className="font-serif text-lg font-semibold tracking-tight sm:text-xl">{t('title')}</h2>
            <p className="max-w-xl text-sm leading-relaxed text-muted-foreground">
              {t('description', { remaining: data.ai_uses_remaining ?? 0 })}
            </p>
          </div>
        </div>
        <Button type="button" className="shrink-0 rounded-full" onClick={() => setInviteOpen(true)}>
          <Sparkles className="mr-2 h-4 w-4" />
          {t('cta')}
        </Button>
      </div>
      <InviteFriendsModal open={inviteOpen} onOpenChange={setInviteOpen} />
    </section>
  );
}
