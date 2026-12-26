'use client';

import { useRef, useState } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { ArrowRight, Camera, ScanLine, Shirt } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { ScanOutfitDialog } from '@/components/scan-outfit-dialog';
import { useOutfitScanHistory } from '@/lib/hooks/use-shopping';
import { cn } from '@/lib/utils';

const STEPS = [
  { key: 'step1', Icon: Camera },
  { key: 'step2', Icon: ScanLine },
  { key: 'step3', Icon: Shirt },
] as const;

export default function ScanPage() {
  const t = useTranslations('dashboard.scan');
  const tScan = useTranslations('wardrobe.scanOutfit');
  const [open, setOpen] = useState(false);
  const [pendingFile, setPendingFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const dragDepth = useRef(0);
  const { data: history } = useOutfitScanHistory();

  const openWithFile = (file?: File | null) => {
    if (file) setPendingFile(file);
    setOpen(true);
  };

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    dragDepth.current = 0;
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file?.type.startsWith('image/')) openWithFile(file);
  };

  return (
    <main className="mx-auto w-full max-w-5xl space-y-10 px-4 py-10 pb-28 sm:px-7 lg:pb-16">
      <header className="animate-fade-up">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">
          {t('eyebrow')}
        </p>
        <h1 className="mt-3 font-serif text-4xl font-semibold tracking-tight sm:text-5xl">
          {t('title')}
        </h1>
        <p className="mt-4 max-w-2xl leading-6 text-muted-foreground">
          {t('description')}
        </p>
      </header>

      <div className="grid gap-6 lg:grid-cols-[1fr_0.9fr]">
        {/* Dropzone */}
        <button
          type="button"
          onClick={() => openWithFile()}
          onDragEnter={(event) => {
            event.preventDefault();
            dragDepth.current += 1;
            setDragging(true);
          }}
          onDragOver={(event) => event.preventDefault()}
          onDragLeave={() => {
            dragDepth.current -= 1;
            if (dragDepth.current <= 0) setDragging(false);
          }}
          onDrop={handleDrop}
          aria-label={t('scanButton')}
          className={cn(
            'group flex min-h-72 flex-col items-center justify-center gap-4 rounded-[2rem] border-2 border-dashed p-8 text-center transition-all duration-300 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:min-h-full',
            dragging
              ? 'scale-[1.01] border-primary bg-accent/60 shadow-lg'
              : 'border-border bg-muted/40 hover:border-primary/60 hover:bg-accent/40 hover:shadow-md',
          )}
        >
          <span
            className={cn(
              'grid h-20 w-20 place-items-center rounded-full bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110',
              dragging && 'scale-110',
            )}
          >
            <ScanLine className="h-9 w-9" aria-hidden="true" />
          </span>
          <span className="font-serif text-2xl font-semibold tracking-tight">{t('scanButton')}</span>
          <span className="max-w-sm text-sm leading-6 text-muted-foreground">{t('hint')}</span>
          <span className="text-sm font-medium text-primary">{tScan('choosePhoto')}</span>
        </button>

        {/* Editorial photo panel */}
        <div className="group relative min-h-64 overflow-hidden rounded-[2rem] border shadow-lg lg:min-h-full">
          <Image
            src="/features/web/digital-wardrobe.jpg"
            alt="A minimalist wardrobe rail with shirts, knitwear, blazers and dresses organized on hangers"
            fill
            sizes="(max-width: 1024px) 100vw, 480px"
            className="object-cover transition-transform duration-700 group-hover:scale-[1.03]"
          />
          <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-black/55 to-transparent" aria-hidden="true" />
          <p className="absolute bottom-4 left-4 right-4 flex items-center gap-2 text-sm font-medium text-white">
            <Shirt className="h-4 w-4 shrink-0" aria-hidden="true" />
            {t('step3')}
          </p>
        </div>
      </div>

      {/* Steps */}
      <div className="grid gap-4 sm:grid-cols-3">
        {STEPS.map(({ key, Icon }, index) => (
          <Card key={key} className="group relative overflow-hidden transition-all duration-300 hover:-translate-y-1 hover:shadow-md">
            <CardContent className="flex flex-col items-start gap-3 py-6">
              <span className="grid h-11 w-11 place-items-center rounded-full bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110">
                <Icon className="h-5 w-5" aria-hidden="true" />
              </span>
              <p className="font-medium leading-relaxed">{t(key)}</p>
            </CardContent>
            <span className="pointer-events-none absolute right-4 top-3 font-serif text-4xl font-semibold text-primary/15" aria-hidden="true">
              {String(index + 1).padStart(2, '0')}
            </span>
          </Card>
        ))}
      </div>

      {/* Recent scans */}
      {history && history.length > 0 ? (
        <section className="space-y-4">
          <div className="flex items-center justify-between gap-4">
            <h2 className="font-serif text-xl font-semibold tracking-tight">{t('recentScans')}</h2>
            <Button asChild variant="outline" size="sm">
              <Link href="/dashboard/wardrobe">
                {t('viewWardrobe')}
                <ArrowRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </div>
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-4">
            {history.slice(0, 8).map((scan) => (
              <Link
                key={scan.id}
                href="/dashboard/wardrobe"
                className="group relative overflow-hidden rounded-2xl bg-muted shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
                aria-label={t('recentScans')}
              >
                {scan.source_image_url ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={scan.source_image_url}
                    alt=""
                    className="aspect-square w-full object-cover transition-transform duration-500 group-hover:scale-105"
                  />
                ) : (
                  <span className="flex aspect-square items-center justify-center text-xs text-muted-foreground">
                    {scan.status}
                  </span>
                )}
                {scan.status !== 'completed' && (
                  <span className="absolute left-2 top-2 rounded-full bg-black/60 px-2 py-0.5 text-[11px] font-medium capitalize text-white backdrop-blur">
                    {scan.status}
                  </span>
                )}
                {scan.garment_item_ids.length > 0 && (
                  <span className="absolute bottom-2 right-2 flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[11px] font-medium text-white backdrop-blur">
                    <Shirt className="h-3 w-3" aria-hidden="true" />
                    {scan.garment_item_ids.length}
                  </span>
                )}
              </Link>
            ))}
          </div>
        </section>
      ) : history ? (
        <section className="flex flex-col items-center gap-2 rounded-[1.75rem] border-2 border-dashed border-border px-6 py-10 text-center">
          <ScanLine className="h-8 w-8 text-muted-foreground" aria-hidden="true" />
          <p className="max-w-sm text-sm text-muted-foreground">{t('hint')}</p>
        </section>
      ) : null}

      <ScanOutfitDialog
        open={open}
        onOpenChange={(next) => {
          setOpen(next);
          if (!next) setPendingFile(null);
        }}
        initialFile={pendingFile}
        onInitialFileConsumed={() => setPendingFile(null)}
      />
    </main>
  );
}
