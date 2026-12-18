import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';
import { invalidateItemCaches } from '@/lib/hooks/cache-invalidation';
import { applySessionToken } from '@/lib/hooks/use-session-token';
import type { Item, ProductImageGeneration } from '@/lib/types';

export function productImagesKey(itemId: string) {
  return ['product-images', itemId] as const;
}

/** Generation history for one garment; polls while a generation is running. */
export function useProductImages(itemId: string | undefined, enabled = true) {
  const { status } = useSession();
  return useQuery({
    queryKey: productImagesKey(itemId ?? ''),
    queryFn: async () => api.get<ProductImageGeneration[]>(`/items/${itemId}/product-images`),
    enabled: enabled && !!itemId && status !== 'loading',
    refetchInterval: (query) =>
      query.state.data?.some((g) => g.status === 'pending' || g.status === 'processing')
        ? 3000
        : false,
    refetchIntervalInBackground: true,
  });
}

/** Queue one explicit generation. Completed results are cache-reused server-side. */
export function useGenerateProductImage(itemId: string) {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (input: { force?: boolean }) => {
      applySessionToken(session);
      return api.post<ProductImageGeneration>(`/items/${itemId}/product-image`, input);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: productImagesKey(itemId) });
    },
  });
}

/** Mark a completed generation as the wardrobe display image for the garment. */
export function useActivateProductImage(itemId: string) {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (generationId: string) => {
      applySessionToken(session);
      return api.post<Item>(`/items/${itemId}/product-images/${generationId}/activate`);
    },
    onSuccess: () => {
      invalidateItemCaches(queryClient, itemId);
      queryClient.invalidateQueries({ queryKey: productImagesKey(itemId) });
    },
  });
}
