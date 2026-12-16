import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { ApiError, api } from '@/lib/api';
import { invalidateItemCaches } from '@/lib/hooks/cache-invalidation';
import { queryKeys } from '@/lib/hooks/query-keys';
import { applySessionToken, useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import type { Box } from '@/lib/split-boxes';

export interface DetectedGarment extends Box {
  type: string;
  subtype?: string | null;
  colors: string[];
  pattern?: string | null;
  material?: string | null;
  style?: string[];
  confidence?: number | null;
  polygon?: [number, number][];
}

export interface SplitGarment extends Box {
  type: string;
  subtype?: string | null;
  colors: string[];
  pattern?: string | null;
  material?: string | null;
  style?: string[];
  confidence?: number | null;
  polygon?: [number, number][];
}

interface DetectGarmentsResponse {
  garments: DetectedGarment[];
}

interface SplitResponse {
  source_id: string;
  item_ids: string[];
}

interface DetectionStartResponse {
  status: 'pending';
}

interface DetectionResultResponse extends DetectGarmentsResponse {
  status: 'done';
}

const DETECTION_POLL_MS = 2000;
const DETECTION_TIMEOUT_MS = 180_000;

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Asks the AI where the garments in an item's photo are. Creates nothing.
 * Detection runs as a background job (the vision call outlives proxy timeouts
 * when awaited inline), so this starts it and polls for the result.
 */
export function useGarmentDetection(itemId: string, enabled: boolean) {
  const { status } = useSession();
  useSetTokenIfAvailable();

  return useQuery({
    queryKey: queryKeys.garmentDetection(itemId),
    queryFn: async (): Promise<DetectGarmentsResponse> => {
      try {
        await api.post<DetectionStartResponse>(`/items/${itemId}/detect-garments/async`);
      } catch (error) {
        // Older backends (mid-deploy skew) have no async endpoint: fall back to
        // the synchronous call instead of failing the dialog outright.
        if (error instanceof ApiError && error.status === 404) {
          return api.post<DetectGarmentsResponse>(`/items/${itemId}/detect-garments`);
        }
        throw error;
      }
      const deadline = Date.now() + DETECTION_TIMEOUT_MS;
      for (;;) {
        const result = await api.get<DetectionResultResponse>(
          `/items/${itemId}/detect-garments/result`,
        );
        if (result.status === 'done') {
          return { garments: result.garments };
        }
        if (Date.now() >= deadline) {
          throw new Error('Garment detection timed out');
        }
        await sleep(DETECTION_POLL_MS);
      }
    },
    enabled: enabled && status !== 'loading',
    retry: false,
    gcTime: 0,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    meta: { toastsOwnErrors: true },
  });
}

/** Makes one item per box from an item's photo and archives the original. */
export function useSplitItem() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async ({ itemId, boxes }: { itemId: string; boxes: SplitGarment[] }) => {
      applySessionToken(session);
      return api.post<SplitResponse>(`/items/${itemId}/split`, {
        boxes: boxes.map(
          ({ left, top, width, height, type, subtype, colors, pattern, material, style, confidence, polygon }) => ({
            left,
            top,
            width,
            height,
            type,
            subtype: subtype ?? null,
            colors,
            pattern: pattern ?? null,
            material: material ?? null,
            style: style ?? [],
            confidence: confidence ?? null,
            polygon: polygon ?? [],
          }),
        ),
      });
    },
    onSuccess: (_, variables) => {
      invalidateItemCaches(queryClient, variables.itemId);
      queryClient.invalidateQueries({ queryKey: queryKeys.taggingProgress });
    },
  });
}

/** Queue a fresh cutout extraction for one split item (runs on the image worker). */
export function useReextractItem() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (itemId: string) => {
      applySessionToken(session);
      return api.post<{ job_id: string }>(`/items/${itemId}/reextract`);
    },
    onSuccess: (_, itemId) => {
      invalidateItemCaches(queryClient, itemId);
      queryClient.invalidateQueries({ queryKey: queryKeys.taggingProgress });
    },
  });
}
