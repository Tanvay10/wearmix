'use client';

import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { ArrowRight, Sparkles } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useItems } from '@/lib/hooks/use-items';
import { useWardrobeProgress } from '@/lib/hooks/use-scan-credits';
import { useOccasionLabel } from '@/lib/hooks/use-translated-constants';

const OCCASION_CHIPS = ['casual', 'office', 'date', 'party', 'wedding', 'sporty'] as const;

export function GrowthStrip() {
  const t = useTranslations('dashboard');
  const occasionLabel = useOccasionLabel();
  const { data } = useItems({}, 1, 24);
  const { data: wardrobeProgress } = useWardrobeProgress();
  const items = data?.items ?? [];
  const recent = items.slice(0, 4);
  // Use the server's valid-item count so this bar matches the 12-item unlock gate.
  const validCount = wardrobeProgress?.valid_count ?? 0;
  const required = wardrobeProgress?.required ?? 12;
  const progress = Math.min(100, Math.round((validCount / required) * 100));

  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
            {t('growth.todayTitle')}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-sm text-muted-foreground">{t('growth.todayDesc')}</p>
          <div className="flex flex-wrap gap-1.5" aria-label={t('growth.occasionsTitle')}>
            {OCCASION_CHIPS.map((occasion) => (
              <Button key={occasion} asChild variant="outline" size="sm" className="rounded-full">
                <Link href="/dashboard/suggest">{occasionLabel(occasion)}</Link>
              </Button>
            ))}
          </div>
          <Button asChild size="sm">
            <Link href="/dashboard/suggest">
              {t('growth.todayCta')}
              <ArrowRight className="ml-1.5 h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </Button>
        </CardContent>
      </Card>

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">{t('growth.recentlyAdded')}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {recent.length > 0 ? (
            <div className="flex gap-2">
              {recent.map((item) => (
                <Link
                  key={item.id}
                  href={`/dashboard/wardrobe?item=${item.id}`}
                  className="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl bg-muted transition-transform duration-300 hover:-translate-y-0.5"
                  aria-label={item.name || item.type}
                >
                  {(item.product_photo_url || item.thumbnail_url || item.image_url) && (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={(item.product_photo_url || item.thumbnail_url || item.image_url)!} alt="" className="h-full w-full object-contain p-1.5" />
                  )}
                </Link>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">{t('growth.noItemsYet')}</p>
          )}
          <div>
            <div className="flex items-center justify-between text-sm">
              <span className="text-muted-foreground">
                {t('growth.wardrobeProgress')} · {t('wardrobeProgress.itemsAdded', { count: validCount, required })}
              </span>
              <span className="font-medium">{progress}%</span>
            </div>
            <div
              className="mt-2 h-2 overflow-hidden rounded-full bg-muted"
              role="progressbar"
              aria-valuenow={validCount}
              aria-valuemin={0}
              aria-valuemax={required}
            >
              <div className="h-full rounded-full bg-primary transition-all duration-500" style={{ width: `${progress}%` }} />
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
