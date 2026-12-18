'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { ArrowRight, Camera, ScanLine, Shirt } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { ScanOutfitDialog } from '@/components/scan-outfit-dialog';
import { useOutfitScanHistory } from '@/lib/hooks/use-shopping';

const STEPS = [
  { key: 'step1', Icon: Camera },
  { key: 'step2', Icon: ScanLine },
  { key: 'step3', Icon: Shirt },
] as const;

export default function ScanPage() {
  const t = useTranslations('dashboard.scan');
  const [open, setOpen] = useState(false);
  const { data: history } = useOutfitScanHistory();

  return (
    <main className="mx-auto w-full max-w-3xl space-y-8 px-4 py-10 pb-28 sm:px-7 lg:pb-16">
      <header className="text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">
          {t('eyebrow')}
        </p>
        <h1 className="mt-2 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
          {t('title')}
        </h1>
        <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
          {t('description')}
        </p>
      </header>

      <Card>
        <CardContent className="flex flex-col items-center gap-4 py-8 text-center">
          <div className="grid h-16 w-16 place-items-center rounded-full bg-muted">
            <ScanLine className="h-7 w-7 text-primary" />
          </div>
          <p className="max-w-md text-sm text-muted-foreground">{t('hint')}</p>
          <Button type="button" size="lg" onClick={() => setOpen(true)}>
            <Camera className="mr-2 h-4 w-4" />
            {t('scanButton')}
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-3 sm:grid-cols-3">
        {STEPS.map(({ key, Icon }) => (
          <Card key={key}>
            <CardContent className="flex flex-col items-center gap-2 py-5 text-center">
              <Icon className="h-5 w-5 text-primary" />
              <p className="text-sm text-muted-foreground">{t(key)}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      {history && history.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-base font-semibold">{t('recentScans')}</h2>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
            {history.slice(0, 8).map((scan) => (
              <Link
                key={scan.id}
                href="/dashboard/wardrobe"
                className="overflow-hidden rounded-xl bg-muted"
                aria-label={t('recentScans')}
              >
                {scan.source_image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={scan.source_image_url}
                    alt=""
                    className="aspect-square w-full object-cover"
                  />
                ) : (
                  <span className="flex aspect-square items-center justify-center text-xs text-muted-foreground">
                    {scan.status}
                  </span>
                )}
              </Link>
            ))}
          </div>
          <Button asChild variant="outline" size="sm">
            <Link href="/dashboard/wardrobe">
              {t('viewWardrobe')}
              <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
            </Link>
          </Button>
        </section>
      )}

      <ScanOutfitDialog open={open} onOpenChange={setOpen} />
    </main>
  );
}
