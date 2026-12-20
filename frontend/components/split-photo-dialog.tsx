'use client';

import { useEffect, useRef, useState } from 'react';
import { Check, ImageOff, Loader2, Plus, Trash2, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { ApiError, api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { AdProcessingController } from '@/components/ads/AdProcessingController';
import { useGarmentDetection, useReextractItem, useSplitItem, type SplitGarment } from '@/lib/hooks/use-split';
import { useDeleteItem, useUpdateItem } from '@/lib/hooks/use-items';
import { useClothingColors, useClothingTypes } from '@/lib/hooks/use-translated-constants';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import type { Item } from '@/lib/types';
import {
  MAX_BOXES,
  moveBox,
  newBox,
  resizeBox,
  type Box,
  type Handle,
} from '@/lib/split-boxes';

interface SplitPhotoDialogProps {
  itemId: string;
  imageUrl: string;
  open: boolean;
  onClose: () => void;
  /** Called after the items were created, so the caller can close what showed the original. */
  onDone?: () => void;
}

interface NumberedBox extends SplitGarment {
  key: number;
  source: 'detected' | 'manual';
}

interface GeneratedGarmentPreview {
  id: string;
  imageUrl?: string;
  overlayUrl?: string;
  type: string;
  needsReview: boolean;
  extracting: boolean;
}

interface Drag {
  key: number;
  mode: 'move' | Handle;
  startX: number;
  startY: number;
  start: Box;
}

const HANDLES: { handle: Handle; className: string }[] = [
  { handle: 'nw', className: '-left-2 -top-2 cursor-nwse-resize' },
  { handle: 'ne', className: '-right-2 -top-2 cursor-nesw-resize' },
  { handle: 'sw', className: '-bottom-2 -left-2 cursor-nesw-resize' },
  { handle: 'se', className: '-bottom-2 -right-2 cursor-nwse-resize' },
];

export function SplitPhotoDialog({ itemId, imageUrl, open, onClose, onDone }: SplitPhotoDialogProps) {
  const t = useTranslations('wardrobe.splitPhoto');
  const tc = useTranslations('common');
  const describeError = useDescribeError();
  const detect = useGarmentDetection(itemId, open);
  const split = useSplitItem();
  const reextract = useReextractItem();
  const updateItem = useUpdateItem();
  const deleteItem = useDeleteItem();
  const clothingTypes = useClothingTypes();
  const clothingColors = useClothingColors();
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [boxes, setBoxes] = useState<NumberedBox[]>([]);
  const [createdItems, setCreatedItems] = useState<GeneratedGarmentPreview[] | null>(null);
  const [loadingCreatedItems, setLoadingCreatedItems] = useState(false);
  const nextKey = useRef(1);
  const frame = useRef<HTMLDivElement>(null);
  const drag = useRef<Drag | null>(null);
  const addedDetectionAt = useRef(0);

  useEffect(() => {
    setBoxes([]);
    setCreatedItems(null);
    setLoadingCreatedItems(false);
    nextKey.current = 1;
    addedDetectionAt.current = 0;
  }, [itemId]);

  useEffect(() => {
    if (!detect.data || detect.dataUpdatedAt === addedDetectionAt.current) return;
    addedDetectionAt.current = detect.dataUpdatedAt;
    const detected = detect.data.garments.map((g) => ({
      key: nextKey.current++,
      source: 'detected' as const,
      type: g.type,
      subtype: g.subtype ?? null,
      colors: g.colors,
      pattern: g.pattern ?? null,
      material: g.material ?? null,
      style: g.style ?? [],
      confidence: g.confidence ?? null,
      polygon: g.polygon ?? [],
      left: g.left,
      top: g.top,
      width: g.width,
      height: g.height,
    }));
    setBoxes((all) => {
      const manual = all.filter((box) => box.source === 'manual');
      const existingDetection = all.filter((box) => box.source === 'detected');
      const detectedToShow = existingDetection.length ? existingDetection : detected;
      return [...manual, ...detectedToShow.slice(0, MAX_BOXES - manual.length)];
    });
  }, [detect.data, detect.dataUpdatedAt]);

  const begin = (event: React.PointerEvent, box: NumberedBox, mode: Drag['mode']) => {
    event.preventDefault();
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag.current = {
      key: box.key,
      mode,
      startX: event.clientX,
      startY: event.clientY,
      start: { left: box.left, top: box.top, width: box.width, height: box.height },
    };
  };

  const update = (event: React.PointerEvent) => {
    const active = drag.current;
    const rect = frame.current?.getBoundingClientRect();
    if (!active || !rect || rect.width === 0 || rect.height === 0) return;
    const dx = (event.clientX - active.startX) / rect.width;
    const dy = (event.clientY - active.startY) / rect.height;
    const next =
      active.mode === 'move'
        ? moveBox(active.start, dx, dy)
        : resizeBox(active.start, active.mode, dx, dy);
    setBoxes((all) => all.map((b) => (b.key === active.key ? { ...b, ...next } : b)));
  };

  const end = () => {
    drag.current = null;
  };

  const handleCreate = async () => {
    let result: { item_ids: string[] };
    try {
      result = await split.mutateAsync({ itemId, boxes });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return;
      const message =
        error instanceof ApiError && error.code === 'IMAGE_GENERATION_FAILED'
          ? t('errors.imageGenerationFailed')
          : describeError(error, t('createFailed'));
      toast.error(message);
      return;
    }

    toast.success(t('created', { count: result.item_ids.length }));
    // The split has committed and the original was archived. Let callers know before the
    // review dialog closes, then show the standalone product photos in this dialog.
    onDone?.();
    setCreatedItems([]);
    setLoadingCreatedItems(true);
    const details = await Promise.allSettled(result.item_ids.map((id) => api.get<Item>(`/items/${id}`)));
    setCreatedItems(
      result.item_ids.map((id, index) => {
        const item = details[index].status === 'fulfilled' ? details[index].value : undefined;
        return {
          id,
          // The AI product photo (when generated) is the e-commerce presentation;
          // the extracted preview is the fallback while it is still pending.
          imageUrl: item?.product_photo_url ?? item?.medium_url ?? item?.image_url,
          overlayUrl: item?.overlay_url ?? undefined,
          type: item?.type ?? 'unknown',
          needsReview: item?.image_review_required ?? true,
          extracting: item?.processing_kind === 'garment_extraction',
        };
      })
    );
    setLoadingCreatedItems(false);
  };

  // Extraction runs in the background (the split itself returns instantly);
  // poll the created items until it settles so previews swap from the raw
  // crop to the clean cutout without reopening the dialog.
  const stillExtracting = createdItems?.some((item) => item.extracting) ?? false;
  const [maskViews, setMaskViews] = useState<Set<string>>(() => new Set());
  const reviewPending =
    createdItems?.filter((item) => item.needsReview && !item.extracting) ?? [];

  const approveItem = async (id: string) => {
    await updateItem.mutateAsync({ id, data: { image_review_required: false } });
    setCreatedItems((all) =>
      (all ?? []).map((entry) => (entry.id === id ? { ...entry, needsReview: false } : entry)),
    );
  };

  const approveAll = async () => {
    const pending = reviewPending;
    const results = await Promise.allSettled(pending.map((item) => approveItem(item.id)));
    if (results.some((r) => r.status === 'rejected')) {
      toast.error(t('approveFailed'));
    } else {
      toast.success(t('approved'));
    }
  };
  useEffect(() => {
    if (!stillExtracting || !createdItems) return;
    const timer = window.setInterval(async () => {
      const pending = createdItems.filter((item) => item.extracting);
      const details = await Promise.allSettled(
        pending.map((item) => api.get<Item>(`/items/${item.id}`)),
      );
      setCreatedItems((all) =>
        (all ?? []).map((entry) => {
          const index = pending.findIndex((item) => item.id === entry.id);
          if (index === -1) return entry;
          const detail = details[index];
          const item = detail.status === 'fulfilled' ? detail.value : undefined;
          if (!item) return entry;
          return {
            ...entry,
            imageUrl: item.product_photo_url ?? item.medium_url ?? item.image_url,
            overlayUrl: item.overlay_url ?? undefined,
            needsReview: item.image_review_required,
            extracting: item.processing_kind === 'garment_extraction',
          };
        }),
      );
    }, 2000);
    return () => window.clearInterval(timer);
    // createdItems intentionally re-subscribed whenever the extracting set changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stillExtracting, createdItems?.length]);

  const detectErrorMessage = (error: unknown) => {
    if (error instanceof ApiError && error.status === 429) return t('errors.rateLimited');
    if (error instanceof ApiError && error.code === 'AI_VISION_DISABLED') {
      return t('errors.visionDisabled');
    }
    if (error instanceof ApiError && error.code === 'AI_UNREACHABLE') {
      return t('errors.aiUnreachable');
    }
    return describeError(error, t('detectFailed'));
  };

  const detecting = detect.isFetching;
  const detectFailed = detect.isError && !detecting;
  const visionDisabled =
    detect.error instanceof ApiError && detect.error.code === 'AI_VISION_DISABLED';
  const noneFound =
    detect.isSuccess && !detecting && boxes.length === 0 && detect.data.garments.length === 0;

  return (
    <Dialog
      open={open}
      onOpenChange={(isOpen) => {
        // The scanner's parent deletes the temporary upload when this dialog closes. Keep the
        // source photo alive while the split request is reading it and generating products.
        if (!isOpen && !split.isPending) onClose();
      }}
    >
      <DialogContent className="z-[60] w-[calc(100vw-1.5rem)] max-w-2xl max-h-[calc(100dvh-7rem)] overflow-y-auto p-4 sm:max-h-[90vh] sm:p-6">
        <AdProcessingController placement="imageExtraction" active={split.isPending || detect.isFetching} />
        {createdItems ? (
          <>
            <DialogHeader className="mb-4 text-left">
              <DialogTitle>{t('resultTitle')}</DialogTitle>
              <DialogDescription>{t('resultDescription')}</DialogDescription>
            </DialogHeader>

            {loadingCreatedItems ? (
              <div className="flex min-h-56 items-center justify-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-5 w-5 animate-spin" />
                {t('loadingResults')}
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3">
                {createdItems.map((item, index) => (
                  <article key={item.id} className="overflow-hidden rounded-xl border border-border/70 bg-card">
                    <div className="relative flex aspect-[4/5] items-center justify-center bg-white p-3">
                      {item.extracting && (
                        <div className="absolute inset-0 z-10 flex flex-col items-center justify-center gap-2 bg-white/70 text-sm text-muted-foreground">
                          <Loader2 className="h-5 w-5 animate-spin" />
                          {t('extracting')}
                        </div>
                      )}
                      {item.overlayUrl && !item.extracting && (
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          className="absolute right-2 top-2 z-20 h-7 px-2 text-xs"
                          onClick={() =>
                            setMaskViews((prev) => {
                              const next = new Set(prev);
                              if (next.has(item.id)) next.delete(item.id);
                              else next.add(item.id);
                              return next;
                            })
                          }
                        >
                          {maskViews.has(item.id) ? t('showImage') : t('showMask')}
                        </Button>
                      )}
                      {item.imageUrl || (item.overlayUrl && maskViews.has(item.id)) ? (
                        // eslint-disable-next-line @next/next/no-img-element
                        <img
                          src={
                            item.overlayUrl && maskViews.has(item.id)
                              ? item.overlayUrl
                              : item.imageUrl
                          }
                          alt={t('generatedImageAlt', { number: index + 1 })}
                          className="h-full w-full object-contain"
                        />
                      ) : (
                        <div className="flex flex-col items-center gap-2 text-center text-xs text-muted-foreground">
                          <ImageOff className="h-6 w-6" />
                          {t('imageUnavailable')}
                        </div>
                      )}
                    </div>
                    <div className="space-y-1.5 p-3">
                      <p className="text-sm font-medium capitalize">
                        {item.type === 'unknown' ? t('boxLabel', { number: index + 1 }) : item.type}
                      </p>
                      {item.needsReview && !item.extracting && (
                        <>
                          <Button
                            type="button"
                            variant="outline"
                            size="sm"
                            className="h-9 w-full"
                            disabled={retryingId === item.id || reextract.isPending}
                            onClick={async () => {
                              setRetryingId(item.id);
                              try {
                                await reextract.mutateAsync(item.id);
                                const refreshed = await api.get<Item>(`/items/${item.id}`).catch(() => null);
                                if (refreshed) {
                                  setCreatedItems((all) =>
                                    (all ?? []).map((entry) =>
                                      entry.id === item.id
                                        ? {
                                            ...entry,
                                            imageUrl: refreshed.medium_url ?? refreshed.image_url,
                                            needsReview: refreshed.image_review_required,
                                            extracting: refreshed.processing_kind === 'garment_extraction',
                                          }
                                        : entry,
                                    ),
                                  );
                                }
                              } catch {
                                // The mutation reports its own errors.
                              } finally {
                                setRetryingId(null);
                              }
                            }}
                          >
                            {retryingId === item.id ? (
                              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                            ) : null}
                            {t('retryExtraction')}
                          </Button>
                          <div className="flex gap-1.5">
                            <Button
                              type="button"
                              size="sm"
                              className="h-9 flex-1"
                              disabled={updateItem.isPending}
                              onClick={async () => {
                                try {
                                  await approveItem(item.id);
                                  toast.success(t('approved'));
                                } catch (error) {
                                  toast.error(describeError(error, t('approveFailed')));
                                }
                              }}
                            >
                              <Check className="mr-1.5 h-3.5 w-3.5" />
                              {t('approve')}
                            </Button>
                            <Button
                              type="button"
                              variant="outline"
                              size="sm"
                              className="h-9 flex-1"
                              disabled={deleteItem.isPending}
                              onClick={async () => {
                                try {
                                  await deleteItem.mutateAsync(item.id);
                                  setCreatedItems((all) => (all ?? []).filter((entry) => entry.id !== item.id));
                                  toast.success(t('removed'));
                                } catch (error) {
                                  toast.error(describeError(error, t('removeFailed')));
                                }
                              }}
                            >
                              <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                              {t('removeItem')}
                            </Button>
                          </div>
                        </>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}

            <div className="mt-4 flex items-center justify-between border-t pt-4">
              {reviewPending.length > 1 ? (
                <Button
                  type="button"
                  variant="outline"
                  disabled={updateItem.isPending}
                  onClick={approveAll}
                >
                  <Check className="mr-1.5 h-4 w-4" />
                  {t('approveAll')}
                </Button>
              ) : (
                <span />
              )}
              <Button onClick={onClose}>{tc('done')}</Button>
            </div>
          </>
        ) : (
          <>
            <DialogHeader>
              <DialogTitle>{t('title')}</DialogTitle>
              <DialogDescription>{t('description')}</DialogDescription>
            </DialogHeader>

        <div className="flex justify-center bg-muted rounded-md p-2">
          <div ref={frame} className="relative inline-block max-w-full touch-none select-none">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={imageUrl}
              alt={t('photoAlt')}
              draggable={false}
              className="block max-h-[50vh] w-auto max-w-full"
            />
            {boxes.map((box, index) => (
              <div
                key={box.key}
                role="group"
                aria-label={t('boxLabel', { number: index + 1 })}
                data-testid={`split-box-${index + 1}`}
                className="absolute cursor-move border-2 border-primary bg-primary/10"
                style={{
                  left: `${box.left * 100}%`,
                  top: `${box.top * 100}%`,
                  width: `${box.width * 100}%`,
                  height: `${box.height * 100}%`,
                  touchAction: 'none',
                }}
                onPointerDown={(e) => begin(e, box, 'move')}
                onPointerMove={update}
                onPointerUp={end}
                onPointerCancel={end}
              >
                <span className="absolute left-0 top-0 rounded-br bg-primary px-1.5 text-xs font-semibold text-primary-foreground">
                  {index + 1}
                </span>
                {HANDLES.map(({ handle, className }) => (
                  <span
                    key={handle}
                    aria-hidden="true"
                    data-handle={handle}
                    className={`absolute h-4 w-4 rounded-full border-2 border-primary bg-background ${className}`}
                    style={{ touchAction: 'none' }}
                    onPointerDown={(e) => begin(e, box, handle)}
                    onPointerMove={update}
                    onPointerUp={end}
                    onPointerCancel={end}
                  />
                ))}
              </div>
            ))}
            <svg
              className="pointer-events-none absolute inset-0 h-full w-full"
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              aria-hidden="true"
            >
              {boxes.map((box) =>
                box.polygon && box.polygon.length >= 3 ? (
                  <polygon
                    key={`polygon-${box.key}`}
                    points={box.polygon.map(([x, y]) => `${x * 100},${y * 100}`).join(' ')}
                    fill="rgba(255,255,255,0.08)"
                    stroke="white"
                    strokeWidth={0.6}
                    strokeDasharray="2.5 1.5"
                    vectorEffect="non-scaling-stroke"
                  />
                ) : null,
              )}
            </svg>
            {detecting && (
              <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center gap-2 bg-background/70 text-sm">
                <Loader2 className="h-5 w-5 animate-spin" />
                {t('detecting')}
              </div>
            )}
          </div>
        </div>

        {detectFailed && (
          <div className="flex items-center justify-between gap-2 text-sm text-destructive">
            <span>{detectErrorMessage(detect.error)}</span>
            {!visionDisabled && (
              <Button variant="outline" size="sm" onClick={() => detect.refetch()}>
                {t('retry')}
              </Button>
            )}
          </div>
        )}
        {noneFound && <p className="text-sm text-muted-foreground">{t('noneFound')}</p>}
        {!detecting && !detectFailed && !noneFound && (
          <p className="text-xs text-muted-foreground">{t('hint')}</p>
        )}

        {boxes.length > 0 && (
          <ul className="space-y-2">
            {boxes.map((box, index) => (
              <li key={box.key} className="flex flex-wrap items-center gap-2 text-sm">
                <span className="min-w-20">{t('boxLabel', { number: index + 1 })}</span>
                <Select
                  value={box.type}
                  onValueChange={(value) =>
                    setBoxes((all) =>
                      all.map((b) => (b.key === box.key ? { ...b, type: value, subtype: null } : b)),
                    )
                  }
                >
                  <SelectTrigger className="h-10 w-36" aria-label={t('garmentType')}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {clothingTypes.map((type) => (
                      <SelectItem key={type.value} value={type.value}>
                        {type.label}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Select
                  value={box.colors[0] ?? 'none'}
                  onValueChange={(value) =>
                    setBoxes((all) =>
                      all.map((b) =>
                        b.key === box.key ? { ...b, colors: value === 'none' ? [] : [value] } : b,
                      ),
                    )
                  }
                >
                  <SelectTrigger className="h-10 w-32" aria-label={t('garmentColor')}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="none">—</SelectItem>
                    {clothingColors.map((color) => (
                      <SelectItem key={color.value} value={color.value}>
                        {color.name}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
                <Button
                  variant="ghost"
                  size="icon"
                  className="h-10 w-10"
                  aria-label={t('removeBox', { number: index + 1 })}
                  onClick={() => setBoxes((all) => all.filter((b) => b.key !== box.key))}
                >
                  <X className="h-4 w-4" />
                </Button>
              </li>
            ))}
          </ul>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            variant="outline"
            size="sm"
            disabled={boxes.length >= MAX_BOXES}
            onClick={() =>
              setBoxes((all) => [
                ...all,
                { key: nextKey.current++, source: 'manual', type: 'unknown', colors: [], ...newBox(all.length) },
              ])
            }
          >
            <Plus className="mr-1 h-4 w-4" />
            {t('addBox')}
          </Button>
          <div className="flex items-center gap-2">
            <Button variant="ghost" onClick={onClose} disabled={split.isPending}>
              {tc('cancel')}
            </Button>
            <Button disabled={detecting || split.isPending || boxes.length === 0} onClick={handleCreate}>
              {split.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
              {t('create', { count: boxes.length })}
            </Button>
          </div>
        </div>
            <p className="text-xs text-muted-foreground">{t('archiveNote')}</p>
          </>
        )}
      </DialogContent>
    </Dialog>
  );
}
