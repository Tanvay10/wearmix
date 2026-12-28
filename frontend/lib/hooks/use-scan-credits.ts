'use client';

import { useQuery } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';

import { api } from '@/lib/api';
import { useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';

export interface ScanAllowance {
  free_available: boolean;
  next_free_at: string | null;
  last_free_scan_at: string | null;
  referral_balance: number;
  total_available: number;
  weekly_remaining: number;
  weekly_total: number;
  cycle_start: string | null;
  next_reset_at: string | null;
}

export interface ReferralHistoryItem {
  id: string;
  name: string;
  status: 'invited' | 'joined' | 'rewarded';
  created_at: string | null;
  reward_at: string | null;
}

export interface ReferralStats {
  code: string;
  link: string;
  friends_invited: number;
  successful_this_month: number;
  monthly_limit: number;
  total_scans_earned: number;
  referral_balance: number;
  history: ReferralHistoryItem[];
}

export function useScanAllowance() {
  const { status } = useSession();
  useSetTokenIfAvailable();
  return useQuery({
    queryKey: ['scan-allowance'],
    queryFn: () => api.get<ScanAllowance>('/users/me/scan-allowance'),
    enabled: status !== 'loading',
  });
}

export function useReferralStats() {
  const { status } = useSession();
  useSetTokenIfAvailable();
  return useQuery({
    queryKey: ['referral-stats'],
    queryFn: () => api.get<ReferralStats>('/auth/referral'),
    enabled: status !== 'loading',
  });
}

export interface WardrobeProgress {
  valid_count: number;
  required: number;
  unlocked: boolean;
  remaining: number;
}

export function useWardrobeProgress() {
  const { status } = useSession();
  useSetTokenIfAvailable();
  return useQuery({
    queryKey: ['wardrobe-progress'],
    queryFn: () => api.get<WardrobeProgress>('/users/me/wardrobe-progress'),
    enabled: status !== 'loading',
  });
}
