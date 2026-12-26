'use client';

import { useMemo, useState } from 'react';
import Image from 'next/image';
import { useTranslations } from 'next-intl';
import { Check, Loader2, RefreshCw, Sparkles, ThumbsDown, X } from 'lucide-react';
import { toast } from 'sonner';

import { ItemPicker } from '@/components/shared/item-picker';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { ITEM_ROLE } from '@/lib/generated/garment-vocabulary';
import type { Item, Outfit, OutfitItem } from '@/lib/types';

type Slot = 'top' | 'bottom' | 'outerwear' | 'shoes' | 'accessories';

function slotOf(item: { type: string; subtype?: string | null }): Slot {
  const role = ITEM_ROLE[item.subtype ?? ''] || ITEM_ROLE[item.type] || '';
  if (role === 'footwear') return 'shoes';
  if (role === 'bottom' || role === 'legwear') return 'bottom';
  if (role === 'outer_layer' || role === 'suit') return 'outerwear';
  if (['base_top', 'mid_layer', 'full_body'].includes(role)) return 'top';
  return 'accessories';
}

function displayUrl(item: OutfitItem | Item): string | undefined {
  return (item as Item).product_photo_url || item.thumbnail_url || item.image_url || undefined;
}

function garmentCaption(item: OutfitItem): string {
  if (item.reason) return item.reason;
  const color = item.primary_color ? `${item.primary_color} ` : '';
  return `${color}${item.type}`;
}

const GROUP_ORDER: { slot: Slot; labelKey: 'top' | 'bottom' | 'outerwear' | 'shoes' | 'accessories' }[] = [
  { slot: 'top', labelKey: 'top' },
  { slot: 'bottom', labelKey: 'bottom' },
  { slot: 'outerwear', labelKey: 'outerwear' },
  { slot: 'shoes', labelKey: 'shoes' },
  { slot: 'accessories', labelKey: 'accessories' },
];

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
  const [pickerSlot, setPickerSlot] = useState<Slot | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [saving, setSaving] = useState(false);

  const displayedIds = useMemo(() => displayed.map((item) => item.id), [displayed]);
  const dirty = useMemo(() => {
    const original = new Set(outfit.items.map((item) => item.id));
    return displayedIds.length !== original.size || displayedIds.some((id) => !original.has(id));
  }, [displayedIds, outfit.items]);

  const groups = useMemo(() => {
    const grouped = new Map<Slot, OutfitItem[]>();
    for (const item of displayed) {
      const slot = slotOf(item);
      grouped.set(slot, [...(grouped.get(slot) ?? []), item]);
    }
    return GROUP_ORDER.filter((group) => (grouped.get(group.slot)?.length ?? 0) > 0).map((group) => ({
      ...group,
      items: grouped.get(group.slot) ?? [],
    }));
  }, [displayed]);

  const swapInSlot = (slot: Slot, candidate: Item) => {
    const current = displayed.find((item) => slotOf(item) === slot);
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
      cutout_url: candidate.cutout_url ?? null,
      product_photo_url: candidate.product_photo_url ?? null,
      layer_type: current?.layer_type ?? null,
      reason: undefined,
      position: current?.position ?? displayed.length,
    };
    setDisplayed((prev) =>
      current ? prev.map((item) => (item.id === current.id ? replacement : item)) : [...prev, replacement],
    );
    setPreviewUrl(null);
    setPickerSlot(null);
  };

  const removeItem = (itemId: string) => {
    setDisplayed((prev) => prev.filter((item) => item.id !== itemId));
    setPreviewUrl(null);
  };

  const handlePreview = async () => {
    if (displayedIds.length === 0) return;
    setPreviewLoading(true);
    try {
      const res = await api.post<{ image_url: string | null }>('/outfits/avatar-preview', {
        item_ids: displayedIds,
        outfit_id: outfit.id,
      });
      if (res.image_url) {
        setPreviewUrl(res.image_url);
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
      toast.error(describeError(error, t('error')));
    } finally {
      setSaving(false);
    }
  };

  const pickerTitle =
    pickerSlot === 'top'
      ? t('visualOutfit.changeTop')
      : pickerSlot === 'bottom'
        ? t('visualOutfit.changeBottom')
        : pickerSlot === 'shoes'
          ? t('visualOutfit.changeShoes')
          : t('baseItem.change');

  return (
    <Card className="mx-auto flex w-full max-w-6xl flex-col overflow-hidden rounded-3xl border-border/60 bg-card/90 shadow-sm">
      {/* Compact header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border/60 p-5 sm:p-7">
        <div className="min-w-0">
          <p className="eyebrow mb-2 flex items-center gap-2">
            <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            {t('visualOutfit.aiStylist')}
            <span className="text-muted-foreground/60">·</span>
            <span className="capitalize">{outfit.occasion.replace(/-/g, ' ')}</span>
          </p>
          <h2 className="max-w-3xl font-serif text-2xl font-semibold leading-tight tracking-tight sm:text-3xl">
            {outfit.reasoning || t('yourOutfit')}
          </h2>
        </div>
      </div>

      {outfit.highlights && outfit.highlights.length > 0 && (
        <div className="flex flex-wrap gap-2 px-5 pt-4 sm:px-7">
          {outfit.highlights.map((highlight, index) => (
            <span key={`${index}-${highlight}`} className="rounded-full bg-muted/80 px-3 py-1.5 text-xs text-muted-foreground">
              {highlight}
            </span>
          ))}
        </div>
      )}

      <div className="space-y-8 p-5 sm:p-7">
        {/* Garment composition strip */}
        {displayed.length > 0 && (
          <div className="grid grid-cols-3 gap-3 sm:grid-cols-4 lg:grid-cols-6" aria-hidden="true">
            {displayed.slice(0, 6).map((item) => (
              <div key={item.id} className="relative aspect-square overflow-hidden rounded-2xl border border-border/60 bg-white">
                {displayUrl(item) ? (
                  <Image src={displayUrl(item)!} alt="" fill className="object-contain p-3" sizes="180px" />
                ) : (
                  <div className="flex h-full items-center justify-center text-xs text-muted-foreground">{item.type}</div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Category groups */}
        {groups.map((group) => (
          <section key={group.slot} aria-label={t(`visualOutfit.${group.labelKey}`)}>
            <h3 className="eyebrow mb-3">{t(`visualOutfit.${group.labelKey}`)}</h3>
            <div className="grid grid-cols-2 gap-4 md:grid-cols-3 xl:grid-cols-4">
              {group.items.map((item) => (
                <div
                  key={item.id}
                  className="group overflow-hidden rounded-2xl border border-border/60 bg-card shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
                >
                  <div className="relative aspect-[4/5] bg-white">
                    {displayUrl(item) ? (
                      <Image
                        src={displayUrl(item)!}
                        alt={item.name || item.type}
                        fill
                        className="object-contain p-4 transition-transform duration-500 group-hover:scale-[1.03]"
                        sizes="(max-width: 640px) 50vw, 280px"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center text-sm capitalize text-muted-foreground">{item.type}</div>
                    )}
                  </div>
                  <div className="p-3">
                    <p className="truncate text-sm font-medium">{item.name || item.type}</p>
                    <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-muted-foreground">{garmentCaption(item)}</p>
                    <div className="mt-3 flex items-center gap-1.5 border-t border-border/50 pt-2.5">
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-7 min-w-0 flex-1 px-2 text-[11px]"
                        onClick={() => setPickerSlot(group.slot)}
                      >
                        {t('baseItem.change')}
                      </Button>
                      <Button
                        type="button"
                        size="icon"
                        variant="ghost"
                        className="h-7 w-7 shrink-0 text-muted-foreground hover:text-destructive"
                        onClick={() => removeItem(item.id)}
                        aria-label={`${t('visualOutfit.removeItem')}: ${item.name || item.type}`}
                        title={t('visualOutfit.removeItem')}
                      >
                        <X className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </section>
        ))}

        {outfit.style_notes && (
          <div className="rounded-xl border-l-2 border-primary/40 bg-muted/45 px-4 py-3 text-sm leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">{t('tip')}</span> {outfit.style_notes}
          </div>
        )}

        {/* Generated flat-lay preview (explicit request only) */}
        {previewUrl && (
          <section aria-label={t('visualOutfit.generatedPreview')}>
            <h3 className="eyebrow mb-3 flex items-center gap-2">
              <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              {t('visualOutfit.generatedPreview')}
            </h3>
            <div className="relative mx-auto aspect-square max-h-[560px] w-full overflow-hidden rounded-[2rem] border shadow-lg">
              <Image src={previewUrl} alt={t('visualOutfit.generatedPreview')} fill className="object-cover" sizes="(max-width: 1024px) 100vw, 700px" />
            </div>
          </section>
        )}

        {/* Actions */}
        <div className="flex flex-wrap items-center justify-center gap-3 border-t border-border/60 pt-5">
          <Button type="button" variant="outline" size="lg" onClick={onTryAnother} className="gap-2">
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            {t('tryAnother')}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            onClick={handlePreview}
            disabled={previewLoading || displayedIds.length === 0}
            className="gap-2"
          >
            {previewLoading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Sparkles className="h-4 w-4" aria-hidden="true" />}
            {previewLoading ? t('visualOutfit.generatingPreview') : t('visualOutfit.previewFlatlay')}
          </Button>
          <Button type="button" size="lg" onClick={handleSave} disabled={saving || displayedIds.length === 0} className="gap-2">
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

      {/* Wardrobe selection drawer for changing one garment */}
      <Dialog open={pickerSlot !== null} onOpenChange={(open) => !open && setPickerSlot(null)}>
        <DialogContent className="max-w-lg">
          <DialogHeader>
            <DialogTitle>{pickerTitle}</DialogTitle>
            <DialogDescription>{t('baseItem.chooseItem')}</DialogDescription>
          </DialogHeader>
          <ItemPicker
            selectedIds={new Set(displayedIds)}
            onToggle={(item) => {
              if (pickerSlot) swapInSlot(pickerSlot, item);
            }}
            heightClass="h-[420px]"
          />
        </DialogContent>
      </Dialog>
    </Card>
  );
}
