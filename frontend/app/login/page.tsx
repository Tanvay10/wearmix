'use client';

import { Suspense, useCallback, useEffect, useState } from 'react';
import { signIn, useSession } from 'next-auth/react';
import { useSearchParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { BrandLogo } from '@/components/brand-logo';
import { API_BASE_PATH } from '@/lib/api';
import { safeCallbackUrl } from '@/lib/callback-url';

const inputClass =
  'w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

function LoginContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { data: session, status } = useSession();
  const t = useTranslations('auth');
  const loggedOut = searchParams.get('loggedOut') === '1';
  const callbackParam = searchParams.get('callbackUrl');
  const getCallbackUrl = useCallback(
    () => safeCallbackUrl(callbackParam, window.location.origin),
    [callbackParam],
  );

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unverified, setUnverified] = useState(false);
  const [resent, setResent] = useState(false);
  const [backendError, setBackendError] = useState<string | null>(null);

  useEffect(() => {
    if (status === 'authenticated' && session?.accessToken) {
      router.push(getCallbackUrl());
    }
  }, [status, session?.accessToken, getCallbackUrl, router]);

  useEffect(() => {
    fetch(`${API_BASE_PATH}/auth/status`)
      .then((res) => res.json())
      .then((data) => {
        if (!data.configured) setBackendError(t('backendError.description'));
      })
      .catch(() => setBackendError(t('backendError.description')));
  }, [t]);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSubmitting(true);
    setError(null);
    const result = await signIn('credentials', {
      email,
      password,
      redirect: false,
      callbackUrl: getCallbackUrl(),
    }).catch(() => null);
    setIsSubmitting(false);
    if (!result?.ok) {
      if (result?.error === 'EMAIL_NOT_VERIFIED') {
        setUnverified(true);
        setError(t('emailNotVerified'));
      } else {
        setError(t('errors.CredentialsSignin'));
      }
      return;
    }
    router.push(getCallbackUrl());
    router.refresh();
  };

  if (status === 'loading') {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-12 bg-muted rounded-md" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {backendError && (
        <div className="rounded-md border border-destructive/30 bg-destructive/10 p-4 text-sm space-y-2">
          <p className="font-medium text-destructive">{t('backendError.title')}</p>
          <p className="text-destructive/90">{backendError}</p>
        </div>
      )}

      {loggedOut && !error && (
        <p className="text-center text-sm text-muted-foreground">{t('signedOut')}</p>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <label htmlFor="email" className="block text-sm font-medium">
            {t('email')}
          </label>
          <input
            id="email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            className={inputClass}
            placeholder="you@example.com"
          />
        </div>
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <label htmlFor="password" className="block text-sm font-medium">
              {t('password')}
            </label>
            <Link href="/forgot-password" className="text-sm text-muted-foreground underline-offset-4 hover:underline">
              {t('forgotPassword')}
            </Link>
          </div>
          <input
            id="password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            className={inputClass}
          />
        </div>

        {error && (
          <div className="rounded-md bg-destructive/15 p-3 text-sm text-destructive" role="alert">
            {error}
            {unverified && !resent && (
              <>
                {' '}
                <button
                  type="button"
                  className="font-medium underline-offset-4 hover:underline"
                  onClick={async () => {
                    setResent(true);
                    await fetch(`${API_BASE_PATH}/auth/resend-verification`, {
                      method: 'POST',
                      headers: { 'Content-Type': 'application/json' },
                      body: JSON.stringify({ email: email.trim() }),
                    }).catch(() => undefined);
                  }}
                >
                  {t('resendVerification')}
                </button>
              </>
            )}
          </div>
        )}

        <button
          type="submit"
          disabled={isSubmitting}
          className="flex w-full items-center justify-center gap-2 rounded-md bg-primary px-4 py-3 text-primary-foreground hover:bg-primary/90 transition-colors disabled:opacity-50"
        >
          {isSubmitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              {t('signingIn')}
            </>
          ) : (
            t('title')
          )}
        </button>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        {t('noAccount')}{' '}
        <Link href="/signup" className="font-medium text-foreground underline-offset-4 hover:underline">
          {t('createAccount')}
        </Link>
      </p>
    </div>
  );
}

export default function LoginPage() {
  const t = useTranslations('auth');

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <div className="flex justify-center mb-4">
            <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[280px]" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">{t('title')}</h1>
          <p className="mt-2 text-muted-foreground">{t('subtitle')}</p>
        </div>

        <Suspense
          fallback={
            <div className="space-y-4 animate-pulse">
              <div className="h-12 bg-muted rounded-md" />
            </div>
          }
        >
          <LoginContent />
        </Suspense>

        <p className="text-center text-sm text-muted-foreground">
          {t('termsAgreementPrefix')}
          <Link href="/terms" className="underline-offset-4 hover:underline">
            {t('termsOfService')}
          </Link>
          {t('andPrivacyPolicy')}
        </p>
      </div>
    </main>
  );
}
