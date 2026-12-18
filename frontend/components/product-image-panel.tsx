'use client';

import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Camera, Check, Loader2, RefreshCw, Search, Sparkles } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { ApiError } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import {
  useActivateProductImage,
  useGenerateProductImage,
  useProductImages,
} from '@/lib/hooks/use-product-images';
import type { Item, ProductImageGeneration } from '@/lib/types';

const ERROR_KEYS: Record<string, string> = {
  PRODUCT_IMAGE_MONTHLY_LIMIT: 'monthlyLimit',
  PRODUCT_IMAGE_GLOBAL_LIMIT: 'globalLimit',
  PRODUCT_IMAGE_SOURCE_UNCLEAR: 'sourceUnclear',
  PRODUCT_IMAGE_SOURCE_MISSING: 'needsCutout',
  PRODUCT_IMAGE_DISABLED: 'disabled',
  AI_QUOTA_EXHAUSTED: 'quotaExhausted',
};

/**
 * AI product photography for one garment. Generation is always explicit
 * (never automatic), results are additional presentation images, and the
 * extracted cutout/preview stays available as the canonical original.
 */
export function ProductImagePanel({ item }: { item: Item }) {
  const t = useTranslations('wardrobe.productImage');
  const describeError = useDescribeError();
  const { data: generations } = useProductImages(item.id);
  const generate = useGenerateProductImage(item.id);
  const activate = useActivateProductImage(item.id);

  const running = generations?.find(
    (g) => g.status === 'pending' || g.status === 'processing',
  );
  const latestCompleted = generations?.find((g) => g.status === 'completed');
  const latestFailed =
    !running && !latestCompleted
      ? generations?.find((g) => g.status === 'failed')
      : undefined;
  const isActive = (g: ProductImageGeneration) =>
    !!g.generated_image_path && item.product_photo_path === g.generated_image_path;
  const busy = generate.isPending || activate.isPending || !!running;
  const sourceUnclear = item.extraction?.method === 'crop_fallback';
  const referenceUrl = item.cutout_url ?? item.medium_url ?? item.image_url;

  const errorMessage = (error: unknown): string => {
    if (error instanceof ApiError && error.code && ERROR_KEYS[error.code]) {
      return t(ERROR_KEYS[error.code]);
    }
    return describeError(error, t('generateFailed'));
  };

  const handleGenerate = async () => {
    try {
      await generate.mutateAsync({ force: !!latestCompleted });
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  const handleActivate = async (generationId: string) => {
    try {
      await activate.mutateAsync(generationId);
      toast.success(t('activated'));
    } catch (error) {
      toast.error(errorMessage(error));
    }
  };

  return (
    <div className="space-y-3 pt-2 border-t">
      <div className="flex items-center gap-2 text-sm font-medium">
        <Camera className="h-4 w-4 text-primary" />
        {t('title')}
        {item.product_photo_url && (
          <Badge variant="secondary" className="text-xs">
            {t('activeDisplay')}
          </Badge>
        )}
      </div>
      <p className="text-xs text-muted-foreground">{t('subtitle')}</p>

      {!item.cutout_url ? (
        <p className="text-xs text-muted-foreground">{t('needsCutout')}</p>
      ) : sourceUnclear ? (
        <p className="text-xs text-muted-foreground">{t('sourceUnclear')}</p>
      ) : (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" disabled={busy} onClick={handleGenerate}>
              {running || generate.isPending ? (
                <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
              ) : latestCompleted ? (
                <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
              ) : (
                <Sparkles className="mr-1.5 h-3.5 w-3.5" />
              )}
              {running ? t('generating') : latestCompleted ? t('regenerate') : t('generate')}
            </Button>
          </div>

          <Button asChild type="button" size="sm" variant="outline">
            <Link href={`/dashboard/discover?garmentId=${item.id}`}>
              <Search className="mr-1.5 h-3.5 w-3.5" />
              {t('findSimilar')}
            </Link>
          </Button>

          {running && (
            <div className="flex items-center gap-2 text-xs text-muted-foreground" role="status">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              {t('generating')}
            </div>
          )}

          {latestFailed && !running && (
            <div className="text-xs">
              <p className="text-destructive">{t('failed')}</p>
              {latestFailed.error_message && (
                <p className="mt-0.5 text-muted-foreground">{latestFailed.error_message}</p>
              )}
            </div>
          )}

          {latestCompleted?.generated_image_url && (
            <div className="space-y-2">
              <div className="grid grid-cols-2 gap-2">
                <figure className="space-y-1">
                  <div className="flex aspect-square items-center justify-center rounded-lg bg-white p-2">
                    {referenceUrl && (
                      // eslint-disable-next-line @next/next/no-img-element
                      <img
                        src={referenceUrl}
                        alt={t('originalCutout')}
                        className="h-full w-full object-contain"
                      />
                    )}
                  </div>
                  <figcaption className="text-center text-xs text-muted-foreground">
                    {t('originalCutout')}
                  </figcaption>
                </figure>
                <figure className="space-y-1">
                  <div className="flex aspect-square items-center justify-center overflow-hidden rounded-lg bg-muted">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={latestCompleted.generated_image_url}
                      alt={t('generatedPhoto')}
                      className="h-full w-full object-cover"
                    />
                  </div>
                  <figcaption className="text-center text-xs text-muted-foreground">
                    {t('generatedPhoto')}
                  </figcaption>
                </figure>
              </div>
              <div className="flex justify-end">
                {isActive(latestCompleted) ? (
                  <Badge variant="secondary" className="text-xs">
                    <Check className="mr-1 h-3 w-3" />
                    {t('activeDisplay')}
                  </Badge>
                ) : (
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    onClick={() => handleActivate(latestCompleted.id)}
                  >
                    {activate.isPending ? (
                      <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />
                    ) : null}
                    {t('useAsWardrobeImage')}
                  </Button>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
