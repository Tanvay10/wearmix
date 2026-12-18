import { useQuery } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';
import { applySessionToken } from '@/lib/hooks/use-session-token';
import type { OutfitScan, SimilarProductsResponse } from '@/lib/types';

/** Similar real products for one wardrobe garment (authorized catalogue). */
export function useSimilarProducts(itemId: string | undefined, enabled = true) {
  const { data: session, status } = useSession();
  return useQuery({
    queryKey: ['similar-products', itemId ?? ''],
    queryFn: async () => {
      applySessionToken(session);
      return api.get<SimilarProductsResponse>(`/items/${itemId}/similar-products`);
    },
    enabled: enabled && !!itemId && status !== 'loading',
  });
}

/** Recent outfit scans for the current user. */
export function useOutfitScanHistory(enabled = true) {
  const { data: session, status } = useSession();
  return useQuery({
    queryKey: ['outfit-scans-history'],
    queryFn: async () => {
      applySessionToken(session);
      return api.get<OutfitScan[]>('/outfit-scans/history');
    },
    enabled: enabled && status !== 'loading',
  });
}
