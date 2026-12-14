const DEFAULT_NEXTAUTH_SECRET_PREFIX = 'change-me-in-production';

export function nextauthSecretProblem(env: Record<string, string | undefined>): string | null {
  const usesDefault = (env.NEXTAUTH_SECRET ?? '').startsWith(DEFAULT_NEXTAUTH_SECRET_PREFIX);
  if (!usesDefault || env.NODE_ENV !== 'production') return null;
  return (
    'NEXTAUTH_SECRET is still the default value. Set a secure NEXTAUTH_SECRET for production; ' +
    'the default is accepted only for local development.'
  );
}
