'use client';

import Image from 'next/image';
import { Bot, Sparkles, Star, Trash2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { useDeletePairing } from '@/lib/hooks/use-pairings';
import { Pairing } from '@/lib/types';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { StarRatingDisplay } from '@/components/shared/star-rating';
import { useOccasionLabel, useTypeLabel } from '@/lib/hooks/use-translated-constants';

interface PairingCardProps {
  pairing: Pairing;
  onFeedback?: () => void;
  onPreview?: () => void;
}

export function PairingCard({ pairing, onFeedback, onPreview }: PairingCardProps) {
  const typeLabel = useTypeLabel();
  const occasionLabel = useOccasionLabel();
  const t = useTranslations('pairings.card');
  const deletePairing = useDeletePairing();
  const handleDelete = async () => {
    try {
      await deletePairing.mutateAsync(pairing.id);
      toast.success(t('deleted'));
    } catch {
      toast.error(t('deleteError'));
    }
  };

  const items = [
    ...pairing.items.filter((item) => item.id !== pairing.source_item?.id),
    ...(pairing.source_item ? [pairing.source_item] : []),
  ];

  return (
    <Card className="group flex h-full flex-col overflow-hidden rounded-[1.6rem] border-border/50 bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:shadow-black/5">
      <div className="relative">
        <button
          type="button"
          onClick={onPreview}
          className="block w-full text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-primary"
          aria-label={t('viewPairing')}
        >
          <div
            className="grid aspect-[4/3] gap-px overflow-hidden bg-muted/70"
            style={{ gridTemplateColumns: `repeat(${Math.max(1, Math.min(3, items.length))}, minmax(0, 1fr))` }}
          >
            {items.slice(0, 3).map((item) => (
                <div key={item.id} className="relative min-w-0 overflow-hidden bg-[hsl(var(--card))]">
                {item.thumbnail_url || item.image_url ? (
                  <Image
                    src={(item.thumbnail_url || item.image_url)!}
                    alt={item.name || typeLabel(item.type)}
                    fill
                    className="object-contain p-4 transition-transform duration-500 group-hover:scale-[1.04]"
                    sizes="(max-width: 768px) 33vw, 16vw"
                  />
                ) : (
                  <div className="flex h-full items-center justify-center px-2 text-center text-xs text-muted-foreground">
                    {typeLabel(item.type)}
                  </div>
                )}
                <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/50 to-transparent px-2 pb-2 pt-7 text-left text-[10px] font-medium text-white sm:text-xs">
                  {item.name || typeLabel(item.type)}
                </span>
              </div>
            ))}
          </div>
        </button>
        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          <Badge className="rounded-full border border-white/60 bg-background/90 text-foreground shadow-sm backdrop-blur hover:bg-background/90">
            <Sparkles className="mr-1 h-3 w-3 text-primary" />{t('badge')}
          </Badge>
          {pairing.source === 'external' && (
            <Badge variant="secondary" className="rounded-full bg-background/90 text-foreground shadow-sm backdrop-blur">
              <Bot className="mr-1 h-3 w-3" />{t('externalBadge')}
            </Badge>
          )}
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="absolute right-2 top-2 h-8 w-8 rounded-full bg-background/90 text-muted-foreground opacity-100 shadow-sm backdrop-blur transition-colors hover:bg-background hover:text-destructive sm:opacity-0 sm:group-hover:opacity-100"
          onClick={handleDelete}
          disabled={deletePairing.isPending}
          aria-label={t('deletePairing')}
        >
          <Trash2 className="h-4 w-4" />
        </Button>
      </div>

      <CardContent className="flex flex-1 flex-col p-4 sm:p-5">
        <div className="mb-3 flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="eyebrow mb-1">{pairing.source_item ? t('builtAround') : occasionLabel(pairing.occasion)}</p>
            <h2 className="truncate font-serif text-lg font-semibold tracking-tight sm:text-xl">
              {pairing.source_item?.name || (pairing.source_item && typeLabel(pairing.source_item.type)) || occasionLabel(pairing.occasion)}
            </h2>
            {pairing.source_item?.primary_color && (
              <p className="mt-0.5 truncate text-sm capitalize text-muted-foreground">{pairing.source_item.primary_color}</p>
            )}
          </div>
          {pairing.formality && <Badge variant="outline" className="shrink-0 rounded-full capitalize">{pairing.formality}</Badge>}
        </div>

        {(pairing.reasoning || pairing.highlights) && (
          <div className="mb-4 space-y-2">
            {pairing.reasoning && <p className="text-sm leading-relaxed text-muted-foreground">{pairing.reasoning}</p>}
            {!!pairing.highlights?.length && (
              <div className="flex flex-wrap gap-1.5">
                {pairing.highlights.slice(0, 3).map((highlight, index) => (
                  <span key={`${index}-${highlight}`} className="rounded-full bg-muted/80 px-2.5 py-1 text-[11px] text-muted-foreground">{highlight}</span>
                ))}
              </div>
            )}
          </div>
        )}

        {pairing.style_notes && (
          <p className="mb-4 border-l-2 border-primary/40 pl-3 text-xs leading-relaxed text-muted-foreground">
            <span className="font-medium text-foreground">{t('tip')} </span>{pairing.style_notes}
          </p>
        )}

        {pairing.feedback && (pairing.feedback.rating || pairing.feedback.comment) && (
          <div className="mb-3 flex items-center gap-2 border-t border-border/60 pt-3">
            {pairing.feedback.rating && <StarRatingDisplay value={pairing.feedback.rating} />}
            {pairing.feedback.comment && <p className="truncate text-xs text-muted-foreground">“{pairing.feedback.comment}”</p>}
          </div>
        )}

        {pairing.status === 'accepted' && onFeedback && (
          <Button variant="outline" className="mt-auto w-full rounded-full" onClick={onFeedback}>
            <Star className="mr-2 h-4 w-4" />{pairing.feedback?.rating ? t('updateRating') : t('rateThisPairing')}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}
