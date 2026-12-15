'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { BrandLogo } from '@/components/brand-logo';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { API_BASE_PATH } from '@/lib/api';

export default function ForgotPasswordPage() {
  const t = useTranslations('auth');
  const [email, setEmail] = useState('');
  const [sent, setSent] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setIsSubmitting(true);
    try {
      await fetch(`${API_BASE_PATH}/auth/forgot-password`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim() }),
      });
    } catch {
      // Generic response either way: never reveal whether the email exists.
    } finally {
      setIsSubmitting(false);
      setSent(true);
    }
  };

  return (
    <main className="flex min-h-screen flex-col items-center justify-center p-4">
      <div className="w-full max-w-md space-y-8">
        <div className="text-center">
          <div className="mb-4 flex justify-center">
            <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[280px]" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">{t('forgotPasswordTitle')}</h1>
          <p className="mt-2 text-muted-foreground">{t('forgotPasswordDescription')}</p>
        </div>

        {sent ? (
          <div className="space-y-4 text-center">
            <div className="rounded-md border border-primary/20 bg-primary/5 p-4 text-sm" role="status">
              {t('resetEmailSent')}
            </div>
            <Link href="/login" className="text-sm font-medium underline-offset-4 hover:underline">
              {t('title')}
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-2">
              <label htmlFor="email" className="block text-sm font-medium">
                {t('email')}
              </label>
              <Input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="you@example.com"
              />
            </div>
            <Button type="submit" disabled={isSubmitting} className="w-full">
              {isSubmitting ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  {t('signingIn')}
                </>
              ) : (
                t('sendResetLink')
              )}
            </Button>
            <p className="text-center text-sm text-muted-foreground">
              <Link href="/login" className="font-medium text-foreground underline-offset-4 hover:underline">
                {t('title')}
              </Link>
            </p>
          </form>
        )}
      </div>
    </main>
  );
}
