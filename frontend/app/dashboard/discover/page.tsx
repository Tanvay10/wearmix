'use client';

import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { ExternalLink, Search } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { useItems } from '@/lib/hooks/use-items';
import { useSimilarProducts } from '@/lib/hooks/use-shopping';
import type { Item } from '@/lib/types';

export default function DiscoverPage() {
  const t = useTranslations('dashboard.discover');
  const searchParams = useSearchParams();
  const garmentParam = searchParams.get('garmentId');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { data: wardrobe } = useItems({ status: 'ready' }, 1, 24);
  const items = wardrobe?.items ?? [];
  const selected: Item | undefined = items.find((i) => i.id === selectedId);
  const { data: similar, isLoading } = useSimilarProducts(selectedId ?? undefined);

  // Deep link from a garment: ?garmentId=… preselects it once items load.
  useEffect(() => {
    if (!garmentParam || selectedId) return;
    if (items.some((i) => i.id === garmentParam)) setSelectedId(garmentParam);
  }, [garmentParam, items, selectedId]);

  const formatPrice = (price: number, currency: string | null | undefined) => {
    try {
      return new Intl.NumberFormat(undefined, {
        style: 'currency',
        currency: currency || 'USD',
      }).format(price);
    } catch {
      return `${price} ${currency ?? ''}`.trim();
    }
  };

  return (
    <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-6 pb-28 sm:px-7 lg:pb-16">
      <header>
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">
          {t('eyebrow')}
        </p>
        <h1 className="mt-2 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
          {t('title')}
        </h1>
        <p className="mt-2 max-w-xl text-sm leading-6 text-muted-foreground">{t('subtitle')}</p>
      </header>

      <section className="space-y-3">
        <h2 className="flex items-center gap-2 text-base font-semibold">
          <Search className="h-4 w-4 text-primary" />
          {t('pickGarment')}
        </h2>
        {items.length > 0 ? (
          <div className="flex gap-2 overflow-x-auto pb-2">
            {items.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setSelectedId(item.id)}
                aria-label={item.name ?? item.type}
                className={`shrink-0 overflow-hidden rounded-xl bg-white ring-offset-2 ${
                  selectedId === item.id ? 'ring-2 ring-primary' : ''
                }`}
              >
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={item.thumbnail_url ?? item.medium_url ?? undefined}
                  alt={item.name ?? item.type}
                  className="h-20 w-20 object-contain"
                />
              </button>
            ))}
          </div>
        ) : (
          <p className="text-sm text-muted-foreground">{t('noGarments')}</p>
        )}
      </section>

      {selected && (
        <section className="space-y-3">
          <div className="flex items-center gap-3">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={selected.medium_url ?? selected.image_url}
              alt={selected.name ?? selected.type}
              className="h-16 w-16 rounded-xl bg-white object-contain"
            />
            <div>
              <p className="font-medium">{selected.name ?? selected.type}</p>
              <p className="text-sm capitalize text-muted-foreground">{selected.type}</p>
            </div>
          </div>

          {isLoading ? (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4" aria-busy="true">
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="aspect-[3/4] animate-pulse rounded-xl bg-muted" />
              ))}
            </div>
          ) : !similar?.configured ? (
            <Card>
              <CardContent className="py-8 text-center">
                <p className="font-medium">{t('notConfigured')}</p>
                <p className="mt-1 text-sm text-muted-foreground">{t('notConfiguredHint')}</p>
              </CardContent>
            </Card>
          ) : similar.products.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center">
                <p className="font-medium">{t('noResults')}</p>
                <p className="mt-1 text-sm text-muted-foreground">{t('noResultsHint')}</p>
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {similar.products.map((product, idx) => (
                <Card key={`${product.url}-${idx}`} className="overflow-hidden">
                  <div className="relative bg-white">
                    {product.image_url ? (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={product.image_url}
                        alt={product.name}
                        className="aspect-[3/4] w-full object-cover"
                      />
                    ) : (
                      <div className="flex aspect-[3/4] items-center justify-center bg-muted font-serif text-2xl text-muted-foreground">
                        {product.name.slice(0, 1)}
                      </div>
                    )}
                    {product.availability && (
                      <Badge className="absolute left-2 top-2" variant="secondary">
                        {product.availability}
                      </Badge>
                    )}
                  </div>
                  <CardContent className="space-y-1 pt-3">
                    <p className="truncate text-sm font-medium">{product.name}</p>
                    {product.brand && (
                      <p className="truncate text-xs text-muted-foreground">{product.brand}</p>
                    )}
                    {product.price != null && (
                      <p className="text-sm font-semibold">
                        {formatPrice(product.price, product.currency)}
                      </p>
                    )}
                    <Button asChild size="sm" variant="outline" className="mt-1 w-full">
                      <a href={product.url} target="_blank" rel="noreferrer noopener">
                        <ExternalLink className="mr-1.5 h-3.5 w-3.5" />
                        {t('viewProduct')}
                      </a>
                    </Button>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>
      )}
    </main>
  );
}
