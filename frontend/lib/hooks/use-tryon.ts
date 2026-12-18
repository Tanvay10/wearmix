import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSession } from 'next-auth/react';
import { api } from '@/lib/api';
import { invalidateItemCaches } from '@/lib/hooks/cache-invalidation';
import { applySessionToken } from '@/lib/hooks/use-session-token';
import type { Item, TryOnJob, UploadedTryOnPhoto } from '@/lib/types';

export function tryOnHistoryKey() {
  return ['try-on-history'] as const;
}

/** The user's try-on history; polls while any job is running. */
export function useTryOnHistory(enabled = true) {
  const { status } = useSession();
  return useQuery({
    queryKey: tryOnHistoryKey(),
    queryFn: async () => api.get<TryOnJob[]>('/try-on/history'),
    enabled: enabled && status !== 'loading',
    refetchInterval: (query) =>
      query.state.data?.some((j) => j.status === 'pending' || j.status === 'processing')
        ? 3000
        : false,
    refetchIntervalInBackground: true,
  });
}

async function uploadPhoto(
  kind: 'person-photo' | 'garment-photo',
  file: File,
): Promise<UploadedTryOnPhoto> {
  const form = new FormData();
  form.append('file', file);
  return api.postForm<UploadedTryOnPhoto>(`/try-on/${kind}`, form);
}

/** Library upload for a try-on source photo (person or garment). */
export function useUploadTryonPhoto(kind: 'person-photo' | 'garment-photo') {
  const { data: session } = useSession();
  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (file: File) => {
      applySessionToken(session);
      return uploadPhoto(kind, file);
    },
  });
}

export interface CreateTryOnInput {
  person_image_path: string;
  garment_item_id?: string;
  garment_image_path?: string;
  category?: string;
  request_key?: string;
  consented: boolean;
}

/** Queue one explicit try-on job (503 while the provider is disabled). */
export function useCreateTryOn() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (input: CreateTryOnInput) => {
      applySessionToken(session);
      return api.post<TryOnJob>('/try-on', input);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: tryOnHistoryKey() });
    },
  });
}

/** Delete one try-on job (and its result image). */
export function useDeleteTryOnJob() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (jobId: string) => {
      applySessionToken(session);
      return api.delete(`/try-on/${jobId}`);
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: tryOnHistoryKey() });
    },
  });
}

/** Save a completed try-on result into the wardrobe as a new garment. */
export function useSaveTryOnResult() {
  const queryClient = useQueryClient();
  const { data: session } = useSession();

  return useMutation({
    meta: { toastsOwnErrors: true },
    mutationFn: async (jobId: string) => {
      applySessionToken(session);
      return api.post<Item>(`/try-on/${jobId}/save`);
    },
    onSuccess: (saved) => {
      invalidateItemCaches(queryClient, saved.id);
      queryClient.invalidateQueries({ queryKey: tryOnHistoryKey() });
    },
  });
}
