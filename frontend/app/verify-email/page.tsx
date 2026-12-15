'use client';

import { Suspense, useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { BrandLogo } from '@/components/brand-logo';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { API_BASE_PATH } from '@/lib/api';

type VerifyState = 'verifying' | 'success' | 'invalid' | 'expired' | 'failed';

function VerifyContent() {
  const searchParams = useSearchParams();
  const t = useTranslations('auth');
  const [state, setState] = useState<VerifyState>('verifying');
  const [resendEmail, setResendEmail] = useState('');
  const [resent, setResent] = useState(false);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const token = searchParams.get('token') ?? '';
    (async () => {
      try {
        const response = await fetch(`${API_BASE_PATH}/auth/verify-email`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ token }),
        });
        if (response.ok) {
          setState('success');
          return;
        }
        const body = await response.json().catch(() => ({}));
        setState(body.error_code === 'VERIFICATION_TOKEN_EXPIRED' ? 'expired' : 'invalid');
      } catch {
        setState('failed');
      }
    })();
  }, [searchParams]);

  const message =
    state === 'verifying'
      ? t('verifyingEmail')
      : state === 'success'
        ? t('verifyEmailSuccess')
        : state === 'expired'
          ? t('verifyEmailExpired')
          : t('verifyEmailInvalid');

  return (
    <div className="space-y-4 text-center">
      <div
        role={state === 'success' ? 'status' : 'alert'}
        className={
          state === 'success'
            ? 'rounded-md border border-primary/20 bg-primary/5 p-4 text-sm'
            : 'rounded-md bg-destructive/15 p-4 text-sm text-destructive'
        }
      >
        {message}
      </div>
      {state === 'success' && (
        <Link
          href="/login"
          className="inline-flex w-full items-center justify-center rounded-md bg-primary px-4 py-3 text-primary-foreground hover:bg-primary/90 transition-colors"
        >
          {t('title')}
        </Link>
      )}
      {(state === 'invalid' || state === 'expired' || state === 'failed') && (
        <>
          {resent ? (
            <p className="text-sm text-muted-foreground">{t('resendVerificationGeneric')}</p>
          ) : (
            <form
              className="flex gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                setResent(true);
                await fetch(`${API_BASE_PATH}/auth/resend-verification`, {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ email: resendEmail.trim() }),
                }).catch(() => undefined);
              }}
            >
              <Input
                type="email"
                required
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder="you@example.com"
                aria-label={t('email')}
                className="min-w-0 flex-1"
              />
              <Button type="submit" variant="outline" className="shrink-0">
                {t('resendVerification')}
              </Button>
            </form>
          )}
          <p className="text-sm text-muted-foreground">
            <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
              {t('title')}
            </Link>
          </p>
        </>
      )}
    </div>
  );
}

export default function VerifyEmailPage() {
  const t = useTranslations('auth');

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <div className="flex justify-center mb-4">
            <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[280px]" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">{t('signUpTitle')}</h1>
        </div>

        <Suspense
          fallback={
            <div className="space-y-4 animate-pulse">
              <div className="h-12 bg-muted rounded-md" />
            </div>
          }
        >
          <VerifyContent />
        </Suspense>
      </div>
    </main>
  );
}
