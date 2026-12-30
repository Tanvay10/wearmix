'use client';

import { Suspense, useCallback, useEffect, useState } from 'react';
import { useSession } from 'next-auth/react';
import { useSearchParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { BrandLogo } from '@/components/brand-logo';
import { API_BASE_PATH } from '@/lib/api';
import { safeCallbackUrl } from '@/lib/callback-url';
import { type ErrorTranslator, translateCode } from '@/lib/errors';
import { useAuthConfig } from '@/lib/hooks/use-auth-config';
import {
  clearInviteCode,
  clearReferralCode,
  readInviteCode,
  readReferralCode,
  rememberInviteCode,
  rememberReferralCode,
  sanitizeInviteCode,
  sanitizeReferralCode,
} from '@/lib/referral-code';

const inputClass =
  'w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

function SignupContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { data: session, status } = useSession();
  const t = useTranslations('auth');
  const tErrors = useTranslations('errors') as unknown as ErrorTranslator;
  const authConfig = useAuthConfig();
  const betaEnabled = authConfig.data?.beta_registration_enabled ?? false;
  const getCallbackUrl = useCallback(
    () => safeCallbackUrl(searchParams.get('callbackUrl'), window.location.origin),
    [searchParams],
  );

  const [name, setName] = useState('');
  const [email, setEmail] = useState(searchParams.get('email') ?? '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [inviteCode, setInviteCode] = useState(
    () => sanitizeInviteCode(searchParams.get('code') ?? searchParams.get('invite')),
  );
  // Invite links land with ?ref=CODE, ?code=CODE, ?invite=CODE, or #CODE
  // (WhatsApp, Telegram, email, etc.). Middleware restores them from a cookie
  // after login redirects, so the code is shown on the signup form automatically.
  const [referralCode, setReferralCode] = useState(() =>
    sanitizeReferralCode(searchParams.get('ref')),
  );
  const [referralApplied, setReferralApplied] = useState(false);

  // Restore invite/referral codes carried by the link (or middleware cookie).
  // Runs once: calling setState + history.replaceState here used to retrigger
  // on every searchParams change, and on some mobile browsers the resulting
  // navigation churn blanked the page right after the form appeared.
  useEffect(() => {
    let fragmentCode = '';
    try {
      fragmentCode = sanitizeInviteCode(decodeURIComponent(window.location.hash.slice(1)));
    } catch {
      fragmentCode = '';
    }
    const fromUrlInvite = sanitizeInviteCode(searchParams.get('code') ?? searchParams.get('invite'));
    const invite = fromUrlInvite || fragmentCode || readInviteCode();
    if (invite) {
      setInviteCode(invite);
      rememberInviteCode(invite);
      if (fragmentCode) {
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
      }
    }

    const fromUrlRef = sanitizeReferralCode(searchParams.get('ref'));
    const referral = fromUrlRef || readReferralCode();
    if (referral) {
      setReferralCode(referral);
      setReferralApplied(true);
      rememberReferralCode(referral);
    }
    // A friend referral code (?ref=) is not a beta invitation code (?code=):
    // keep the two in their separate fields so a referral is never submitted
    // to /beta/claim, which would reject it and block signup.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [resent, setResent] = useState(false);

  // Navigate in an effect, not during render: pushing during render can
  // loop (push -> re-render -> push) and blank the page on mobile browsers
  // when a stale session cookie is present on the signup page.
  useEffect(() => {
    if (status === 'authenticated' && session?.accessToken) {
      router.replace(getCallbackUrl());
    }
  }, [status, session?.accessToken, getCallbackUrl, router]);

  if (status === 'authenticated' && session?.accessToken) {
    return null;
  }

  const failFrom = async (response: Response) => {
    const body = await response.json().catch(() => ({}));
    const coded =
      typeof body.error_code === 'string'
        ? translateCode(body.error_code, undefined, tErrors)
        : undefined;
    setError(coded ?? body.detail ?? t('signupFailed'));
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError(t('passwordTooShort'));
      return;
    }
    if (password !== confirmPassword) {
      setError(t('passwordMismatch'));
      return;
    }
    setIsSubmitting(true);
    try {
      // Private beta: reserve the invitation for this email first; account
      // creation then redeems it in the same backend transaction. A referral
      // code doubles as an invitation (the backend admits it directly), so
      // never claim it as a beta token - that claim would only fail.
      const invitation = inviteCode.trim();
      const sameAsReferral =
        invitation !== ''
        && referralCode.trim() !== ''
        && invitation.toUpperCase() === referralCode.trim().toUpperCase();
      if (betaEnabled && invitation && !sameAsReferral) {
        const claim = await fetch(`${API_BASE_PATH}/beta/claim`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ code: inviteCode.trim(), email: email.trim() }),
        });
        if (!claim.ok) {
          await failFrom(claim);
          return;
        }
      }
      const response = await fetch(`${API_BASE_PATH}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          email: email.trim(),
          password,
          display_name: name.trim(),
          ...(referralCode.trim() ? { referral_code: referralCode.trim() } : {}),
        }),
      });
      if (!response.ok) {
        await failFrom(response);
        return;
      }
      // Account created but unverified: the backend emailed a verification
      // link. Sign-in stays blocked until it is redeemed, so show the
      // check-your-inbox state instead of signing in here.
      clearReferralCode();
      clearInviteCode();
      setSent(true);
    } catch {
      setError(t('signupFailed'));
    } finally {
      setIsSubmitting(false);
    }
  };

  if (sent) {
    return (
      <div className="space-y-4 text-center">
        <div className="rounded-md border border-primary/20 bg-primary/5 p-4 text-sm" role="status">
          <p className="font-medium">{t('checkYourInbox')}</p>
          <p className="mt-1 text-muted-foreground">{t('verificationEmailSent', { email: email.trim() })}</p>
        </div>
        <button
          type="button"
          disabled={resent}
          onClick={async () => {
            setResent(true);
            await fetch(`${API_BASE_PATH}/auth/resend-verification`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ email: email.trim() }),
            }).catch(() => undefined);
          }}
          className="text-sm font-medium underline-offset-4 hover:underline disabled:no-underline disabled:text-muted-foreground"
        >
          {t('resendVerification')}
        </button>
        <p className="text-sm text-muted-foreground">
          <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
            {t('title')}
          </Link>
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-2">
          <label htmlFor="name" className="block text-sm font-medium">
            {t('displayName')}
          </label>
          <input
            id="name"
            type="text"
            autoComplete="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className={inputClass}
            placeholder={t('namePlaceholder')}
          />
        </div>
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
          <label htmlFor="password" className="block text-sm font-medium">
            {t('password')}
          </label>
          <input
            id="password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={8}
            className={inputClass}
          />
        </div>
        <div className="space-y-2">
          <label htmlFor="confirmPassword" className="block text-sm font-medium">
            {t('confirmPassword')}
          </label>
          <input
            id="confirmPassword"
            type="password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
            className={inputClass}
          />
        </div>
        {referralCode && (
          <div className="space-y-2 rounded-md border border-primary/20 bg-primary/5 p-3">
            <div className="flex items-center justify-between gap-2">
              <label htmlFor="referralCode" className="block text-sm font-medium">
                {t('referralCode')}
              </label>
              <button
                type="button"
                onClick={() => {
                  setReferralCode('');
                  setReferralApplied(false);
                  clearReferralCode();
                }}
                className="text-xs font-medium text-muted-foreground underline-offset-4 hover:underline"
              >
                {t('removeReferralCode')}
              </button>
            </div>
            <input
              id="referralCode"
              type="text"
              value={referralCode}
              onChange={(e) => setReferralCode(sanitizeReferralCode(e.target.value))}
              className={inputClass}
              autoComplete="off"
            />
            {referralApplied && (
              <p className="text-xs text-muted-foreground">{t('referralCodeApplied')}</p>
            )}
          </div>
        )}
        {betaEnabled && (
          <div className="space-y-2">
            <label htmlFor="inviteCode" className="block text-sm font-medium">
              {t('inviteCode')}
            </label>
            <input
              id="inviteCode"
              type="text"
              value={inviteCode}
              onChange={(e) => setInviteCode(e.target.value)}
              className={inputClass}
              placeholder={t('inviteCodePlaceholder')}
            />
          </div>
        )}

        {error && (
          <div className="rounded-md bg-destructive/15 p-3 text-sm text-destructive" role="alert">
            {error}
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
              {t('signingUp')}
            </>
          ) : (
            t('createAccount')
          )}
        </button>
      </form>

      <p className="text-center text-sm text-muted-foreground">
        {t('alreadyHaveAccount')}{' '}
        <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
          {t('title')}
        </Link>
      </p>
    </div>
  );
}

export default function SignupPage() {
  const t = useTranslations('auth');

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <div className="flex justify-center mb-4">
            <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[280px]" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">{t('signUpTitle')}</h1>
          <p className="mt-2 text-muted-foreground">{t('subtitle')}</p>
        </div>

        <Suspense
          fallback={
            <div className="space-y-4 animate-pulse">
              <div className="h-12 bg-muted rounded-md" />
            </div>
          }
        >
          <SignupContent />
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
