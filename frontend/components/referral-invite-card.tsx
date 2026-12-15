'use client';

import { useQuery } from '@tanstack/react-query';
import { Sparkles, Users } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { InviteShareControls } from '@/components/invite-share-controls';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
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

/**
 * Invite-a-friend card: your personal signup link. Each friend who creates and
 * verifies an account grants more AI uses (see backend ai_quota settings).
 */
export function ReferralInviteCard() {
  const t = useTranslations('settings.referral');
  const { data, isLoading } = useQuery({
    queryKey: ['auth-referral'],
    queryFn: () => api.get<ReferralStatus>('/auth/referral'),
    staleTime: 60_000,
    retry: false,
  });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Users className="h-5 w-5" />
          {t('title')}
        </CardTitle>
        <CardDescription>{t('description')}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-3">
          <Input
            readOnly
            value={data?.link ?? ''}
            placeholder={isLoading ? '…' : ''}
            aria-label={t('linkLabel')}
            onFocus={(e) => e.currentTarget.select()}
          />
          <InviteShareControls link={data?.link ?? ''} />
        </div>
        {data && (
          <div className="flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted-foreground">
            <span>{t('friendsInvited', { count: data.friends_invited })}</span>
            <span className="inline-flex items-center gap-1.5">
              <Sparkles className="h-4 w-4 text-primary" />
              {data.unlimited
                ? t('unlimited')
                : t('aiUses', { remaining: data.ai_uses_remaining ?? 0, allowance: data.ai_uses_allowance ?? 0 })}
            </span>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
