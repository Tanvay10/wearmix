'use client';

import { useQuery } from '@tanstack/react-query';
import { Sparkles, Users } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { InviteShareControls } from '@/components/invite-share-controls';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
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
 * Invite-a-friend modal opened from the dashboard banner: personal referral
 * link with copy action and live invite/usage stats. Each friend who signs
 * up and verifies their email unlocks more AI use (see backend ai_quota).
 */
export function InviteFriendsModal({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const t = useTranslations('settings.referral');
  const { data, isLoading } = useQuery({
    queryKey: ['auth-referral'],
    queryFn: () => api.get<ReferralStatus>('/auth/referral'),
    staleTime: 60_000,
    retry: false,
    enabled: open,
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="w-[calc(100vw-1.5rem)] max-w-md p-5 sm:p-6">
        <DialogHeader className="text-left">
          <DialogTitle className="flex items-center gap-2">
            <Users className="h-5 w-5 text-primary" />
            {t('title')}
          </DialogTitle>
          <DialogDescription>{t('description')}</DialogDescription>
        </DialogHeader>

        <div className="space-y-4">
          <div className="space-y-2">
            <label htmlFor="referral-link" className="text-sm font-medium">
              {t('linkLabel')}
            </label>
            <Input
              id="referral-link"
              readOnly
              value={data?.link ?? ''}
              placeholder={isLoading ? '…' : ''}
              className="min-w-0 flex-1"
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
                  : t('aiUses', {
                      remaining: data.ai_uses_remaining ?? 0,
                      allowance: data.ai_uses_allowance ?? 0,
                    })}
              </span>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
