'use client';

import { useEffect, useMemo, useRef, useState } from 'react';
import Image from 'next/image';
import { useTranslations } from 'next-intl';
import * as DialogPrimitive from '@radix-ui/react-dialog';
import { Check, ChevronLeft, ChevronRight, Loader2, RefreshCw, Sparkles, ThumbsDown, X } from 'lucide-react';
import { toast } from 'sonner';

import { ItemPicker } from '@/components/shared/item-picker';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { useTypeLabel } from '@/lib/hooks/use-translated-constants';
import { ITEM_ROLE } from '@/lib/generated/garment-vocabulary';
import type { Item, Outfit, OutfitItem } from '@/lib/types';
import { cn } from '@/lib/utils';

type Slot = 'top' | 'bottom' | 'outerwear' | 'shoes' | 'accessories';

const SLOT_ORDER: Slot[] = ['top', 'bottom', 'outerwear', 'shoes', 'accessories'];

const SLOT_FILTER_TYPES: Record<Slot, string[]> = {
  top: ['shirt', 't-shirt', 'top', 'sweater', 'blouse', 'polo', 'tank-top', 'camisole', 'sweatshirt', 'hoodie'],
  bottom: ['pants', 'jeans', 'shorts', 'skirt', 'leggings', 'overalls'],
  outerwear: ['jacket', 'coat', 'blazer', 'poncho', 'vest', 'suit'],
  shoes: ['shoes', 'sneakers', 'boots', 'sandals', 'heels', 'flats'],
  accessories: ['bag', 'hat', 'scarf', 'belt', 'tie', 'watch', 'accessories'],
};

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
  const typeLabel = useTypeLabel();
  const describeError = useDescribeError();
  const [displayed, setDisplayed] = useState<OutfitItem[]>(outfit.items);
  const [pickerSlot, setPickerSlot] = useState<Slot | null>(null);
  const [pickerFilter, setPickerFilter] = useState<string | undefined>(undefined);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [lastSwappedId, setLastSwappedId] = useState<string | null>(null);
  const [scrollProgress, setScrollProgress] = useState(0);
  const [dragging, setDragging] = useState(false);

  const railRef = useRef<HTMLDivElement>(null);
  const dragStart = useRef<{ x: number; left: number } | null>(null);
  const suppressClick = useRef(false);

  const displayedIds = useMemo(() => displayed.map((item) => item.id), [displayed]);
  const dirty = useMemo(() => {
    const original = new Set(outfit.items.map((item) => item.id));
    return displayedIds.length !== original.size || displayedIds.some((id) => !original.has(id));
  }, [displayedIds, outfit.items]);

  const ordered = useMemo(
    () =>
      [...displayed].sort(
        (a, b) => SLOT_ORDER.indexOf(slotOf(a)) - SLOT_ORDER.indexOf(slotOf(b)) || a.position - b.position,
      ),
    [displayed],
  );

  const slotLabel = (slot: Slot) =>
    slot === 'top'
      ? t('visualOutfit.top')
      : slot === 'bottom'
        ? t('visualOutfit.bottom')
        : slot === 'outerwear'
          ? t('visualOutfit.outerwear')
          : slot === 'shoes'
            ? t('visualOutfit.shoes')
            : t('visualOutfit.accessories');

  const scrollRail = (dir: 1 | -1) => {
    const rail = railRef.current;
    if (!rail) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    rail.scrollBy({ left: dir * rail.clientWidth * 0.75, behavior: reduced ? 'auto' : 'smooth' });
  };

  const updateProgress = () => {
    const rail = railRef.current;
    if (!rail) return;
    const max = rail.scrollWidth - rail.clientWidth;
    setScrollProgress(max > 0 ? rail.scrollLeft / max : 0);
  };

  // Vertical wheel over the rail scrolls it horizontally — but only while
  // it can still move that way, so the page keeps scrolling at the edges.
  useEffect(() => {
    const rail = railRef.current;
    if (!rail) return;
    const onWheel = (event: WheelEvent) => {
      if (Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
      const max = rail.scrollWidth - rail.clientWidth;
      if (max <= 0) return;
      const next = rail.scrollLeft + event.deltaY;
      if (next < 0 || next > max) return;
      event.preventDefault();
      rail.scrollLeft = next;
    };
    rail.addEventListener('wheel', onWheel, { passive: false });
    return () => rail.removeEventListener('wheel', onWheel);
  }, [displayed.length]);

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
    setLastSwappedId(candidate.id);
    window.setTimeout(() => setLastSwappedId(null), 1400);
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

  const openPicker = (slot: Slot) => {
    setPickerFilter(undefined);
    setPickerSlot(slot);
  };

  return (
    <Card className="animate-fade-up mx-auto flex w-full max-w-6xl flex-col overflow-hidden rounded-3xl border-border/60 bg-card/90 shadow-sm">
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

      <div className="space-y-6 p-5 sm:p-7">
        {/* Horizontal garment carousel */}
        {displayed.length > 0 ? (
          <div className="relative">
            <div
              ref={railRef}
              tabIndex={0}
              role="region"
              aria-label={t('visualOutfit.garmentCarousel')}
              onScroll={updateProgress}
              onKeyDown={(event) => {
                if (event.key === 'ArrowRight') {
                  event.preventDefault();
                  scrollRail(1);
                } else if (event.key === 'ArrowLeft') {
                  event.preventDefault();
                  scrollRail(-1);
                } else if (event.key === 'Home') {
                  event.preventDefault();
                  railRef.current?.scrollTo({ left: 0, behavior: 'smooth' });
                } else if (event.key === 'End') {
                  event.preventDefault();
                  const rail = railRef.current;
                  if (rail) rail.scrollTo({ left: rail.scrollWidth, behavior: 'smooth' });
                }
              }}
              onPointerDown={(event) => {
                if (event.pointerType !== 'mouse') return;
                const rail = railRef.current;
                if (!rail) return;
                dragStart.current = { x: event.clientX, left: rail.scrollLeft };
                setDragging(true);
                rail.setPointerCapture(event.pointerId);
              }}
              onPointerMove={(event) => {
                const rail = railRef.current;
                if (!rail || !dragStart.current) return;
                const dx = dragStart.current.x - event.clientX;
                if (Math.abs(dx) > 6) suppressClick.current = true;
                rail.scrollLeft = dragStart.current.left + dx;
              }}
              onPointerUp={(event) => {
                dragStart.current = null;
                setDragging(false);
                try {
                  railRef.current?.releasePointerCapture(event.pointerId);
                } catch {
                  // capture already released
                }
              }}
              onPointerCancel={() => {
                dragStart.current = null;
                setDragging(false);
              }}
              onClickCapture={(event) => {
                if (suppressClick.current) {
                  event.preventDefault();
                  event.stopPropagation();
                  suppressClick.current = false;
                }
              }}
              style={{ touchAction: 'pan-y' }}
              className={cn(
                'scrollbar-none flex snap-x snap-mandatory gap-4 overflow-x-auto scroll-smooth px-1 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                dragging ? 'cursor-grabbing' : 'cursor-grab',
              )}
            >
              {ordered.map((item, index) => {
                const slot = slotOf(item);
                const swapped = item.id === lastSwappedId;
                return (
                  <article
                    key={item.id}
                    className={cn(
                      'group animate-fade-up w-[220px] shrink-0 snap-start overflow-hidden rounded-2xl border border-border/60 bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-lg sm:w-[260px]',
                      swapped && 'ring-2 ring-primary/70 shadow-lg',
                    )}
                    style={{ animationDelay: `${index * 70}ms` }}
                  >
                    <div className="relative aspect-[4/5] bg-white">
                      <span className="absolute left-3 top-3 z-10 rounded-full bg-black/55 px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wide text-white backdrop-blur">
                        {slotLabel(slot)}
                      </span>
                      {displayUrl(item) ? (
                        <Image
                          src={displayUrl(item)!}
                          alt={item.name || item.type}
                          fill
                          className="object-contain p-5 transition-transform duration-500 group-hover:scale-[1.04]"
                          sizes="(max-width: 640px) 220px, 260px"
                        />
                      ) : (
                        <div className="flex h-full items-center justify-center text-sm capitalize text-muted-foreground">{item.type}</div>
                      )}
                    </div>
                    <div className="p-3">
                      <p className="truncate text-sm font-medium">{item.name || item.type}</p>
                      <p className="mt-0.5 line-clamp-2 min-h-8 text-xs leading-relaxed text-muted-foreground">{garmentCaption(item)}</p>
                      <div className="mt-2.5 flex items-center gap-1.5 border-t border-border/50 pt-2.5">
                        <Button
                          type="button"
                          size="sm"
                          variant="outline"
                          className="h-7 min-w-0 flex-1 px-2 text-[11px]"
                          onClick={() => openPicker(slot)}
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
                  </article>
                );
              })}
            </div>

            <button
              type="button"
              onClick={() => scrollRail(-1)}
              aria-label="Previous garments"
              className="absolute -left-2 top-1/3 z-10 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border bg-background/90 shadow-md backdrop-blur transition-all duration-300 hover:scale-105 hover:shadow-lg sm:flex"
            >
              <ChevronLeft className="h-5 w-5" aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => scrollRail(1)}
              aria-label="Next garments"
              className="absolute -right-2 top-1/3 z-10 hidden h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full border bg-background/90 shadow-md backdrop-blur transition-all duration-300 hover:scale-105 hover:shadow-lg sm:flex"
            >
              <ChevronRight className="h-5 w-5" aria-hidden="true" />
            </button>

            <div className="mx-auto mt-2 h-1 w-40 overflow-hidden rounded-full bg-border" aria-hidden="true">
              <div
                className="h-full rounded-full bg-primary transition-[width] duration-150"
                style={{ width: `${Math.max(8, Math.round(scrollProgress * 100))}%` }}
              />
            </div>
          </div>
        ) : (
          <div className="rounded-2xl border-2 border-dashed border-border px-6 py-14 text-center text-sm text-muted-foreground">
            {t('visualOutfit.noGarment')}
          </div>
        )}

        {outfit.style_notes && (
          <div className="rounded-xl border-l-2 border-primary/40 bg-muted/45 px-4 py-3 text-sm leading-relaxed text-muted-foreground">
            <span className="font-semibold text-foreground">{t('tip')}</span> {outfit.style_notes}
          </div>
        )}

        {/* Generated flat-lay preview (explicit request only) */}
        {(previewLoading || previewUrl) && (
          <section aria-label={t('visualOutfit.generatedPreview')}>
            <h3 className="eyebrow mb-3 flex items-center gap-2">
              <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              {t('visualOutfit.generatedPreview')}
            </h3>
            <div className="relative mx-auto aspect-square max-h-[560px] w-full overflow-hidden rounded-[2rem] border bg-muted shadow-lg">
              {previewUrl ? (
                <Image src={previewUrl} alt={t('visualOutfit.generatedPreview')} fill className="object-cover" sizes="(max-width: 1024px) 100vw, 700px" />
              ) : (
                <div className="flex h-full flex-col items-center justify-center gap-4 p-8">
                  <div className="grid w-full max-w-md grid-cols-3 gap-3" aria-hidden="true">
                    {[0, 1, 2, 3, 4, 5].map((i) => (
                      <div key={i} className="aspect-square animate-pulse rounded-xl bg-border/60" />
                    ))}
                  </div>
                  <div className="h-1.5 w-48 overflow-hidden rounded-full bg-border" aria-hidden="true">
                    <div className="carousel-progress h-full w-full origin-left bg-primary" style={{ animationDuration: '1.6s', animationIterationCount: 'infinite' }} />
                  </div>
                  <p className="text-sm font-medium text-muted-foreground">{t('visualOutfit.generatingPreview')}</p>
                </div>
              )}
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

      {/* Wardrobe selection drawer (side on desktop, bottom sheet on mobile) */}
      <DialogPrimitive.Root
        open={pickerSlot !== null}
        onOpenChange={(open) => {
          if (!open) {
            setPickerSlot(null);
            setPickerFilter(undefined);
          }
        }}
      >
        <DialogPrimitive.Portal>
          <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-black/60 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=open]:fade-in-0 data-[state=closed]:fade-out-0" />
          <DialogPrimitive.Content className="fixed inset-x-0 bottom-0 z-50 flex max-h-[88dvh] flex-col gap-4 rounded-t-[2rem] bg-background p-5 shadow-xl focus:outline-none data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=open]:fade-in-0 data-[state=closed]:fade-out-0 data-[state=open]:slide-in-from-bottom-8 data-[state=closed]:slide-out-to-bottom-8 sm:inset-x-auto sm:right-0 sm:top-0 sm:h-full sm:max-h-none sm:w-full sm:max-w-md sm:rounded-none sm:data-[state=open]:slide-in-from-right-8 sm:data-[state=closed]:slide-out-to-right-8">
            <DialogPrimitive.Title className="font-serif text-xl font-semibold tracking-tight">
              {pickerSlot === 'top'
                ? t('visualOutfit.changeTop')
                : pickerSlot === 'bottom'
                  ? t('visualOutfit.changeBottom')
                  : pickerSlot === 'shoes'
                    ? t('visualOutfit.changeShoes')
                    : t('baseItem.change')}
            </DialogPrimitive.Title>
            <DialogPrimitive.Description className="sr-only">{t('baseItem.chooseItem')}</DialogPrimitive.Description>
            {pickerSlot && (
              <div className="flex flex-wrap gap-1.5" role="group" aria-label={t('baseItem.chooseItem')}>
                <button
                  type="button"
                  aria-pressed={pickerFilter === undefined}
                  onClick={() => setPickerFilter(undefined)}
                  className={cn(
                    'rounded-full px-3 py-1.5 text-xs font-medium transition-colors',
                    pickerFilter === undefined ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground hover:text-foreground',
                  )}
                >
                  {t('baseItem.all')}
                </button>
                {SLOT_FILTER_TYPES[pickerSlot].map((type) => (
                  <button
                    key={type}
                    type="button"
                    aria-pressed={pickerFilter === type}
                    onClick={() => setPickerFilter(type)}
                    className={cn(
                      'rounded-full px-3 py-1.5 text-xs font-medium capitalize transition-colors',
                      pickerFilter === type ? 'bg-primary text-primary-foreground' : 'bg-muted text-muted-foreground hover:text-foreground',
                    )}
                  >
                    {typeLabel(type)}
                  </button>
                ))}
              </div>
            )}
            {pickerSlot && (
              <ItemPicker
                key={`${pickerSlot}-${pickerFilter ?? 'all'}`}
                selectedIds={new Set(displayedIds)}
                filterType={pickerFilter}
                onToggle={(item) => swapInSlot(pickerSlot, item)}
                heightClass="h-[52dvh] sm:h-[calc(100dvh-260px)]"
              />
            )}
            <DialogPrimitive.Close asChild>
              <button
                type="button"
                aria-label={t('dismissOutfit')}
                className="absolute right-4 top-4 rounded-full border bg-background p-1.5 shadow-sm transition-colors hover:bg-accent focus:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </DialogPrimitive.Close>
          </DialogPrimitive.Content>
        </DialogPrimitive.Portal>
      </DialogPrimitive.Root>
    </Card>
  );
}
