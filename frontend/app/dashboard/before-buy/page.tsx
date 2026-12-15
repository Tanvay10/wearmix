'use client';

import { Check, Lock, Shirt, Sparkles, Upload, UserRound } from 'lucide-react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';

const STEPS = [
  { key: 'bullet1', Icon: Upload },
  { key: 'bullet2', Icon: Shirt },
  { key: 'bullet3', Icon: UserRound },
  { key: 'bullet4', Icon: Sparkles },
] as const;

/**
 * Before Buy is locked behind a Coming Soon teaser: when it launches you'll
 * upload a product photo, see which wardrobe pieces work with it, select
 * them, add your own full photo, and try everything on virtually.
 */
export default function BeforeBuyPage() {
  const t = useTranslations('dashboard.beforeBuyComingSoon');
  const tn = useTranslations('nav');

  return (
    <main className="mx-auto w-full max-w-3xl space-y-8 px-4 py-10 pb-28 sm:px-7 lg:pb-16">
      <header className="text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">
          {t('eyebrow')}
        </p>
        <div className="mx-auto mt-4 grid h-16 w-16 place-items-center rounded-full bg-muted">
          <Lock className="h-7 w-7 text-muted-foreground" />
        </div>
        <h1 className="mt-4 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
          {tn('beforeBuy')}
        </h1>
        <p className="mx-auto mt-3 max-w-xl text-base font-medium">{t('title')}</p>
        <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
          {t('description')}
        </p>
      </header>

      <Card>
        <CardContent className="space-y-4 p-5 sm:p-6">
          {STEPS.map(({ key, Icon }) => (
            <div key={key} className="flex items-center gap-3">
              <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-primary/10 text-primary">
                <Icon className="h-5 w-5" />
              </span>
              <p className="text-sm leading-relaxed">{t(key)}</p>
              <Check className="ml-auto h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
            </div>
          ))}
        </CardContent>
      </Card>

      <div className="text-center">
        <Button asChild className="rounded-full">
          <Link href="/dashboard">{t('cta')}</Link>
        </Button>
      </div>
    </main>
  );
}
