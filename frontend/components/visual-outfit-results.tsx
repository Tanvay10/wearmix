'use client';

import { useMemo, useState } from 'react';
import Image from 'next/image';
import { useTranslations } from 'next-intl';
import { Check, Loader2, RefreshCw, Sparkles, ThumbsDown } from 'lucide-react';
import { toast } from 'sonner';

import { FashionAvatar } from '@/components/fashion-avatar';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { useItems } from '@/lib/hooks/use-items';
import { ITEM_ROLE } from '@/lib/generated/garment-vocabulary';
import type { Item, Outfit, OutfitItem } from '@/lib/types';
import { cn } from '@/lib/utils';

type Slot = 'top' | 'bottom' | 'shoes' | 'other';

function slotOf(item: { type: string; subtype?: string | null }): Slot {
  const role = ITEM_ROLE[item.subtype ?? ''] || ITEM_ROLE[item.type] || '';
  if (role === 'footwear') return 'shoes';
  if (role === 'bottom' || role === 'legwear') return 'bottom';
  if (['base_top', 'mid_layer', 'outer_layer', 'suit', 'full_body'].includes(role)) return 'top';
  return 'other';
}

function displayUrl(item: OutfitItem | Item): string | undefined {
  return (item as Item).product_photo_url || item.thumbnail_url || item.image_url || undefined;
}

function garmentCaption(item: OutfitItem): string {
  if (item.reason) return item.reason;
  const color = item.primary_color ? `${item.primary_color} ` : '';
  return `${color}${item.type}`;
}

function SlotPanel({
  title,
  item,
  alternatives,
  onSelect,
  onCycle,
  changeLabel,
  emptyLabel,
}: {
  title: string;
  item?: OutfitItem;
  alternatives: Item[];
  onSelect: (item: Item) => void;
  onCycle: () => void;
  changeLabel: string;
  emptyLabel: string;
}) {
  return (
    <div className="space-y-3">
      <h3 className="eyebrow">{title}</h3>
      {item ? (
        <div className="overflow-hidden rounded-2xl border border-border/60 bg-background shadow-sm">
          <div className="relative aspect-[4/5] bg-muted/55">
            {displayUrl(item) ? (
              <Image
                src={displayUrl(item)!}
                alt={item.name || item.type}
                fill
                className="object-contain p-4"
                sizes="(max-width: 640px) 50vw, 260px"
              />
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-muted-foreground">{item.type}</div>
            )}
          </div>
          <div className="p-3">
            <p className="truncate text-sm font-medium">{item.name || item.type}</p>
            <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-muted-foreground">{garmentCaption(item)}</p>
            <Button
              type="button"
              size="sm"
              variant="outline"
              className="mt-3 w-full"
              onClick={onCycle}
              disabled={alternatives.length === 0}
            >
              {changeLabel}
            </Button>
          </div>
        </div>
      ) : (
        <div className="flex aspect-[4/5] flex-col items-center justify-center gap-3 rounded-2xl border-2 border-dashed border-border bg-muted/30 p-4 text-center">
          <p className="text-sm text-muted-foreground">{emptyLabel}</p>
          {alternatives.length > 0 && (
            <Button type="button" size="sm" variant="outline" onClick={onCycle}>
              {changeLabel}
            </Button>
          )}
        </div>
      )}

      {alternatives.length > 0 && (
        <div className="flex gap-2" aria-label={title}>
          {alternatives.slice(0, 3).map((alt) => (
            <button
              key={alt.id}
              type="button"
              onClick={() => onSelect(alt)}
              title={alt.name || alt.type}
              aria-label={alt.name || alt.type}
              className="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl border border-border/60 bg-muted/50 opacity-55 transition-all duration-300 hover:-translate-y-0.5 hover:opacity-100 hover:shadow-md focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {displayUrl(alt) ? (
                <Image src={displayUrl(alt)!} alt="" fill className="object-contain p-1.5" sizes="64px" />
              ) : (
                <span className="flex h-full items-center justify-center text-xs text-muted-foreground">{alt.type}</span>
              )}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

export function VisualOutfitResults({
  outfit,
  onTryAnother,
  onAccept,
  onReject,
}: {
  outfit: Outfit;
  onTryAnother: () => void;
  onAccept: (outfit?: Outfit) => void;
  onReject: (outfit?: Outfit) => void;
}) {
  const t = useTranslations('suggest');
  const describeError = useDescribeError();
  const [displayed, setDisplayed] = useState<OutfitItem[]>(outfit.items);
  const [gender, setGender] = useState<'male' | 'female'>('male');
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const { data: wardrobeData } = useItems({ status: 'ready', is_archived: false }, 1, 60);
  const wardrobeItems = useMemo(() => wardrobeData?.items ?? [], [wardrobeData]);

  const displayedIds = useMemo(() => displayed.map((item) => item.id), [displayed]);
  const dirty = useMemo(() => {
    const original = new Set(outfit.items.map((item) => item.id));
    return displayedIds.length !== original.size || displayedIds.some((id) => !original.has(id));
  }, [displayedIds, outfit.items]);

  const bySlot = useMemo(() => {
    const groups: Record<Slot, OutfitItem[]> = { top: [], bottom: [], shoes: [], other: [] };
    for (const item of displayed) groups[slotOf(item)].push(item);
    return groups;
  }, [displayed]);

  const alternativesFor = (slot: Slot) =>
    wardrobeItems.filter((item) => slotOf(item) === slot && !displayedIds.includes(item.id));

  const swapInSlot = (slot: Slot, candidate: Item) => {
    const current = bySlot[slot][0];
    const replacement: OutfitItem = {
      id: candidate.id,
      type: candidate.type,
      subtype: candidate.subtype ?? null,
      name: candidate.name ?? null,
      primary_color: candidate.primary_color ?? null,
      colors: candidate.colors ?? [],
      image_path: candidate.image_path ?? null,
      thumbnail_path: candidate.thumbnail_path ?? null,
      image_url: candidate.image_url ?? null,
      thumbnail_url: displayUrl(candidate) ?? null,
      layer_type: current?.layer_type ?? null,
      position: current?.position ?? displayed.length,
    };
    setDisplayed((prev) =>
      current ? prev.map((item) => (item.id === current.id ? replacement : item)) : [...prev, replacement],
    );
    setPreviewUrl(null);
  };

  const cycleSlot = (slot: Slot) => {
    const [next] = alternativesFor(slot);
    if (next) swapInSlot(slot, next);
  };

  const handlePreview = async () => {
    if (displayedIds.length === 0) return;
    setPreviewLoading(true);
    try {
      const res = await api.post<{ image_url: string | null }>('/outfits/avatar-preview', {
        item_ids: displayedIds,
        avatar_gender: gender,
        outfit_id: outfit.id,
      });
      if (res.image_url) {
        setPreviewUrl(res.image_url);
        toast.success(t('visualOutfit.previewReady'));
      } else {
        toast.error(t('visualOutfit.previewFailed'));
      }
    } catch (error) {
      toast.error(describeError(error, t('visualOutfit.previewFailed')));
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleSave = async () => {
    if (!dirty) {
      onAccept(outfit);
      return;
    }
    setSaving(true);
    try {
      const created = await api.post<Outfit>('/outfits/studio', {
        items: displayedIds,
        occasion: outfit.occasion,
        name: outfit.reasoning?.slice(0, 100) || undefined,
      });
      toast.success(t('visualOutfit.outfitSaved'));
      onAccept(created);
    } catch (error) {
      toast.error(describeError(error, t('visualOutfit.previewFailed')));
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="mx-auto flex w-full max-w-6xl flex-col overflow-hidden rounded-3xl border-border/60 bg-card/90 shadow-sm">
      <div className="border-b border-border/60 p-5 sm:p-7">
        <p className="eyebrow mb-2 flex items-center gap-2">
          <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
          {t('yourOutfit')}
        </p>
        <h2 className="max-w-3xl font-serif text-2xl font-semibold leading-tight tracking-tight sm:text-3xl">
          {outfit.reasoning || t('yourOutfit')}
        </h2>
        {outfit.highlights && outfit.highlights.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {outfit.highlights.map((highlight, index) => (
              <span key={`${index}-${highlight}`} className="rounded-full bg-muted/80 px-3 py-1.5 text-xs text-muted-foreground">
                {highlight}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="space-y-8 p-5 sm:p-7">
        <div className="grid items-start gap-6 lg:grid-cols-[1fr_minmax(230px,300px)_1fr]">
          {/* Top slot */}
          <div className="order-2 lg:order-1">
            <SlotPanel
              title={t('visualOutfit.top')}
              item={bySlot.top[0]}
              alternatives={alternativesFor('top')}
              onSelect={(candidate) => swapInSlot('top', candidate)}
              onCycle={() => cycleSlot('top')}
              changeLabel={t('visualOutfit.changeTop')}
              emptyLabel={t('visualOutfit.noGarment')}
            />
          </div>

          {/* Avatar (centre) */}
          <div className="order-1 lg:order-2">
            <div className="mb-3 flex justify-center" role="group" aria-label={t('visualOutfit.previewOnAvatar')}>
              <div className="inline-flex rounded-full bg-muted p-1">
                {(['male', 'female'] as const).map((value) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={gender === value}
                    onClick={() => {
                      setGender(value);
                      setPreviewUrl(null);
                    }}
                    className={cn(
                      'rounded-full px-4 py-1.5 text-sm font-medium transition-all duration-300',
                      gender === value ? 'bg-background shadow-sm' : 'text-muted-foreground hover:text-foreground',
                    )}
                  >
                    {t(value === 'male' ? 'visualOutfit.male' : 'visualOutfit.female')}
                  </button>
                ))}
              </div>
            </div>
            <div
              className="on-light-surface relative mx-auto aspect-[3/4] max-h-[540px] w-full overflow-hidden rounded-[2rem] border border-[#E5D9C9] shadow-lg"
              style={{
                background:
                  'radial-gradient(circle at 82% 12%, #ECE5F5 0%, transparent 52%), radial-gradient(circle at 8% 92%, #F4E2D8 0%, transparent 48%), linear-gradient(180deg, #FCF9F4, #F4ECDF)',
              }}
            >
              {previewUrl ? (
                <Image src={previewUrl} alt={t('visualOutfit.aiPreview')} fill className="object-cover" sizes="(max-width: 1024px) 80vw, 300px" />
              ) : (
                <FashionAvatar gender={gender} className="h-full w-full p-5" />
              )}
              {previewUrl && (
                <span className="absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-[11px] font-medium text-white backdrop-blur">
                  {t('visualOutfit.aiPreview')}
                </span>
              )}
              {previewLoading && (
                <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-white/60 backdrop-blur-[2px]">
                  <Loader2 className="h-8 w-8 animate-spin text-primary" aria-hidden="true" />
                  <p className="text-sm font-medium text-[#24211F]">{t('visualOutfit.generatingPreview')}</p>
                </div>
              )}
            </div>
            <Button
              type="button"
              size="lg"
              className="mt-4 w-full gap-2"
              onClick={handlePreview}
              disabled={previewLoading || displayedIds.length === 0}
            >
              {previewLoading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Sparkles className="h-4 w-4" aria-hidden="true" />}
              {t('visualOutfit.previewOnAvatar')}
            </Button>
          </div>

          {/* Bottom slot */}
          <div className="order-3">
            <SlotPanel
              title={t('visualOutfit.bottom')}
              item={bySlot.bottom[0]}
              alternatives={alternativesFor('bottom')}
              onSelect={(candidate) => swapInSlot('bottom', candidate)}
              onCycle={() => cycleSlot('bottom')}
              changeLabel={t('visualOutfit.changeBottom')}
              emptyLabel={t('visualOutfit.noGarment')}
            />
          </div>
        </div>

        {/* Shoes slot */}
        <div className="mx-auto w-full max-w-sm">
          <SlotPanel
            title={t('visualOutfit.shoes')}
            item={bySlot.shoes[0]}
            alternatives={alternativesFor('shoes')}
            onSelect={(candidate) => swapInSlot('shoes', candidate)}
            onCycle={() => cycleSlot('shoes')}
            changeLabel={t('visualOutfit.changeShoes')}
            emptyLabel={t('visualOutfit.noGarment')}
          />
        </div>

        {/* Other pieces (layers, accessories) */}
        {bySlot.other.length > 0 && (
          <div>
            <h3 className="eyebrow mb-3">{t('visualOutfit.finishingTouches')}</h3>
            <div className="flex gap-3 overflow-x-auto pb-1">
              {bySlot.other.map((item) => (
                <div key={item.id} className="w-24 shrink-0">
                  <div className="relative aspect-square overflow-hidden rounded-xl border border-border/60 bg-muted/50">
                    {displayUrl(item) ? (
                      <Image src={displayUrl(item)!} alt={item.name || item.type} fill className="object-contain p-2" sizes="96px" />
                    ) : (
                      <div className="flex h-full items-center justify-center text-xs text-muted-foreground">{item.type}</div>
                    )}
                  </div>
                  <p className="mt-1.5 truncate text-xs font-medium">{item.name || item.type}</p>
                  <p className="truncate text-[11px] text-muted-foreground">{garmentCaption(item)}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {outfit.style_notes && (
          <div className="rounded-xl border-l-2 border-primary/40 bg-muted/45 px-4 py-3 text-sm leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">{t('tip')}</span> {outfit.style_notes}
          </div>
        )}

        {/* Actions */}
        <div className="flex flex-wrap items-center justify-center gap-3 border-t border-border/60 pt-5">
          <Button type="button" variant="outline" size="lg" onClick={onTryAnother} className="gap-2">
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            {t('tryAnother')}
          </Button>
          <Button type="button" size="lg" onClick={handleSave} disabled={saving} className="gap-2">
            {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Check className="h-4 w-4" aria-hidden="true" />}
            {t('visualOutfit.saveOutfit')}
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="lg"
            onClick={() => onReject(outfit)}
            aria-label={t('dismissOutfit')}
            className="text-muted-foreground hover:text-destructive"
          >
            <ThumbsDown className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>
    </Card>
  );
}
