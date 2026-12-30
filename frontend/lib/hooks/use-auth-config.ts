'use client';

import { useQuery } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { queryKeys } from '@/lib/hooks/query-keys';

export interface AuthConfig {
  beta_registration_enabled: boolean;
  // Set when the deployment sits behind a forward-auth proxy. The config
  // endpoint may omit it, which reads as "not forward-auth".
  forward_auth?: boolean;
  dev_mode?: boolean;
  oidc?: { enabled: boolean; issuer_url: string | null; client_id: string | null };
}

export function useAuthConfig() {
  return useQuery({
    queryKey: queryKeys.authConfig,
    queryFn: () => api.get<AuthConfig>('/auth/config'),
    staleTime: Infinity,
    retry: false,
  });
}
