'use client';

import Link from 'next/link';
import { FormEvent, Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import { ArrowRight, Loader2, Sparkles } from 'lucide-react';
import { BrandLogo } from '@/components/brand-logo';
import { rememberInviteCode } from '@/lib/referral-code';

const messages: Record<string, string> = {
  BETA_INVITE_INVALID: 'That invitation code is not valid. Check it and try again.',
  BETA_INVITE_EXPIRED: 'That invitation has expired. Ask your Wearmix contact for a new one.',
  BETA_INVITE_USED: 'That invitation has already been used.',
  BETA_INVITE_RESERVED: 'That code is being used for another email address.',
  BETA_CAPACITY_REACHED: 'Beta registration is currently full. Please check back soon.',
  BETA_REGISTRATION_CLOSED: 'Private beta registration is currently closed.',
};

function BetaWelcomeContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [code, setCode] = useState(() => searchParams.get('code') ?? '');
  const [email, setEmail] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    // Current invite links carry ?code= (survives messengers like WhatsApp);
    // older links used the URL fragment — accept that too, then strip it.
    const queryCode = searchParams.get('code') ?? searchParams.get('invite');
    if (queryCode) {
      rememberInviteCode(queryCode);
      return;
    }
    const fragmentCode = window.location.hash.slice(1);
    if (!fragmentCode) return;
    try {
      const decoded = decodeURIComponent(fragmentCode);
      setCode(decoded);
      rememberInviteCode(decoded);
      window.history.replaceState(null, '', window.location.pathname);
    } catch {
      setError('That invitation link is malformed. Ask your Wearmix contact for a new one.');
    }
  }, [searchParams]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError('');
    try {
      const response = await fetch('/api/v1/beta/claim', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code: code.trim(), email: email.trim() }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        setError(messages[body.error_code] || body.detail || 'We could not verify that invitation. Please try again.');
        return;
      }
      router.push(
        `/signup?email=${encodeURIComponent(email.trim())}&code=${encodeURIComponent(code.trim())}`,
      );
    } catch {
      setError('Wearmix could not be reached. Please try again in a moment.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#f7f5f1] px-4 py-12 text-[#25231f] dark:bg-[#171614] dark:text-[#f5f2ed]">
      <div aria-hidden className="pointer-events-none absolute -right-28 -top-28 h-96 w-96 rounded-full bg-[#dcd5e8]/50 blur-3xl" />
      <section className="relative w-full max-w-lg rounded-[2rem] border border-black/5 bg-white/90 p-7 shadow-[0_24px_80px_rgba(42,37,31,.10)] dark:border-white/10 dark:bg-[#211f1c]/95 sm:p-10">
        <div className="mb-8 flex justify-center">
          <BrandLogo alt="Wearmix" className="h-auto w-44 max-w-full" />
        </div>
        <div className="mb-8 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#e9e4ef] text-[#756486] dark:bg-[#38313f] dark:text-[#d6c7e8]">
          <Sparkles className="h-6 w-6" />
        </div>
        <p className="text-xs font-semibold uppercase tracking-[.2em] text-muted-foreground">Private Beta</p>
        <h1 className="mt-3 font-serif text-4xl font-semibold tracking-tight">A more considered closet.</h1>
        <p className="mt-4 text-sm leading-6 text-muted-foreground">
          You’re invited to shape Wearmix before its public launch. Enter your personal invitation and the email address you’ll use with your sign-in provider.
        </p>

        <form onSubmit={submit} className="mt-8 space-y-5">
          <div className="space-y-2">
            <label htmlFor="invite-code" className="text-sm font-medium">Invitation code</label>
            <input id="invite-code" required minLength={12} autoCapitalize="none" autoComplete="one-time-code" value={code} onChange={(event) => setCode(event.target.value)} className="h-12 w-full rounded-xl border border-input bg-background px-4 font-mono text-sm tracking-wide outline-none focus-visible:ring-2 focus-visible:ring-ring" placeholder="Paste your private code" />
          </div>
          <div className="space-y-2">
            <label htmlFor="invite-email" className="text-sm font-medium">Sign-in email</label>
            <input id="invite-email" required type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} className="h-12 w-full rounded-xl border border-input bg-background px-4 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring" placeholder="you@example.com" />
            <p className="text-xs leading-5 text-muted-foreground">Your code is reserved for this address for 30 minutes. Complete registration by signing in with the same verified email.</p>
          </div>
          {error && <p role="alert" className="rounded-xl border border-destructive/25 bg-destructive/10 p-3 text-sm text-destructive">{error}</p>}
          <button type="submit" disabled={submitting} className="flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#6d765e] px-5 text-sm font-semibold text-white transition hover:bg-[#5d6650] disabled:opacity-60">
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <>Continue to sign in <ArrowRight className="h-4 w-4" /></>}
          </button>
        </form>
        <p className="mt-6 text-center text-sm text-muted-foreground">Already in Wearmix? <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">Sign in</Link></p>
      </section>
    </main>
  );
}

export default function BetaWelcomePage() {
  return (
    <Suspense
      fallback={
        <main className="flex min-h-screen items-center justify-center bg-[#f7f5f1] p-4 dark:bg-[#171614]">
          <BrandLogo alt="Wearmix" className="h-auto w-44 max-w-full" />
        </main>
      }
    >
      <BetaWelcomeContent />
    </Suspense>
  );
}
