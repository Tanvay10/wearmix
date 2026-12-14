'use client';

import Link from 'next/link';
import Image from 'next/image';
import { useState } from 'react';
import {
  BookmarkCheck,
  Bot,
  Check,
  Heart,
  Layers,
  Loader2,
  RefreshCw,
  Shirt,
  Sparkles,
  Trash2,
} from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog';
import { Button } from '@/components/ui/button';
import { cn, formatDate, formatRelativeDate } from '@/lib/utils';
import type { Outfit } from '@/lib/hooks/use-outfits';
import { useOutfitTitle } from '@/lib/hooks/use-outfit-title';
import { useUserToday } from '@/lib/hooks/use-user';
import { useOccasionLabel, useTypeLabel } from '@/lib/hooks/use-translated-constants';
import { useLocale, useTranslations, type createTranslator } from 'next-intl';
import type outfitsMessages from '@/messages/en/outfits.json';

interface OutfitCardProps {
  outfit: Outfit;
  onClick?: () => void;
  selectMode?: boolean;
  selected?: boolean;
  onSelect?: (id: string, checked: boolean) => void;
  collectionActions?: boolean;
  worn?: boolean;
  wearing?: boolean;
  deleting?: boolean;
  favoriting?: boolean;
  onMarkWorn?: (outfit: Outfit) => void;
  onDelete?: (outfit: Outfit) => Promise<void>;
  onToggleFavorite?: (outfit: Outfit) => void;
}

// Typed against the en catalog because the app does not register its messages with next-intl,
// so useTranslations alone accepts any string and a mistyped key would only show at render.
export type OutfitCardTranslator = ReturnType<
  typeof createTranslator<{ outfits: typeof outfitsMessages }, 'outfits.cards'>
>;

function getSourceBadge(outfit: Outfit, t: OutfitCardTranslator): {
  label: string;
  icon: React.ReactNode;
  className: string;
} | null {
  if (outfit.replaces_outfit_id) {
    return {
      label: t('replacement'),
      icon: <RefreshCw className="h-3 w-3" />,
      className: 'bg-orange-100 text-orange-700 border-orange-200',
    };
  }
  if (
    outfit.cloned_from_outfit_id &&
    outfit.source === 'manual' &&
    outfit.scheduled_for
  ) {
    return {
      label: t('worn'),
      icon: <BookmarkCheck className="h-3 w-3" />,
      className: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    };
  }
  if (outfit.source === 'manual') {
    return {
      label: t('studio'),
      icon: <Shirt className="h-3 w-3" />,
      className: 'bg-purple-100 text-purple-700 border-purple-200',
    };
  }
  if (outfit.source === 'pairing') {
    return {
      label: t('pairing'),
      icon: <Layers className="h-3 w-3" />,
      className: 'bg-amber-100 text-amber-700 border-amber-200',
    };
  }
  if (outfit.source === 'external') {
    return {
      label: t('external'),
      icon: <Bot className="h-3 w-3" />,
      className: 'bg-teal-100 text-teal-700 border-teal-200',
    };
  }
  return {
    label: t('ai'),
    icon: <Sparkles className="h-3 w-3" />,
    className: 'bg-blue-100 text-blue-700 border-blue-200',
  };
}

function getWearSummary(
  outfit: Outfit,
  t: OutfitCardTranslator,
  locale: string,
  today: string,
): string {
  const count = outfit.wear_count ?? 0;
  const lastWorn = outfit.last_worn_at;
  const sameYear = lastWorn?.slice(0, 4) === today.slice(0, 4);
  const date = lastWorn
    ? formatDate(lastWorn, locale, {
        month: 'short',
        day: 'numeric',
        ...(sameYear ? {} : { year: 'numeric' }),
      })
    : '';
  return t('wearSummary', { count, date });
}

function getMetaLabel(outfit: Outfit, t: OutfitCardTranslator, locale: string, today: string): string {
  if (!outfit.scheduled_for) {
    if (outfit.wear_count == null) return t('lookbookTemplate');
    return getWearSummary(outfit, t, locale, today);
  }
  try {
    return formatRelativeDate(outfit.scheduled_for, locale, today);
  } catch {
    return outfit.scheduled_for;
  }
}

export function OutfitCard({
  outfit,
  onClick,
  selectMode,
  selected,
  onSelect,
  collectionActions = false,
  worn = false,
  wearing = false,
  deleting = false,
  favoriting = false,
  onMarkWorn,
  onDelete,
  onToggleFavorite,
}: OutfitCardProps) {
  const typeLabel = useTypeLabel();
  const t: OutfitCardTranslator = useTranslations('outfits.cards');
  const to = useTranslations('outfits');
  const tc = useTranslations('common');
  const locale = useLocale();
  const getUserToday = useUserToday();
  const occasionLabel = useOccasionLabel();
  const getTitle = useOutfitTitle();
  const badge = getSourceBadge(outfit, t);
  const visibleItems = outfit.items.slice(0, 4);
  const overflow = outfit.items.length - visibleItems.length;
  const [deleteOpen, setDeleteOpen] = useState(false);

  const handleCheckboxClick = (e: React.MouseEvent) => {
    e.stopPropagation();
  };

  const handleCardClick = selectMode
    ? () => onSelect?.(outfit.id, !selected)
    : onClick;

  const isFavorite = !!outfit.favorite;
  const favoriteLabel = isFavorite ? t('unfavorite') : t('favorite');
  const favoriteButton = onToggleFavorite ? (
    <Button
      type="button"
      variant="ghost"
      size="icon"
      className="h-10 w-10 shrink-0 rounded-full text-muted-foreground hover:bg-rose-50 hover:text-rose-500 sm:h-9 sm:w-9"
      disabled={favoriting}
      aria-pressed={isFavorite}
      aria-label={favoriteLabel}
      title={favoriteLabel}
      onClick={(event) => {
        event.stopPropagation();
        onToggleFavorite(outfit);
      }}
    >
      <Heart className={cn('h-5 w-5', isFavorite && 'fill-rose-500 text-rose-500')} />
    </Button>
  ) : null;

  const preview = (
    <div className="relative aspect-[3/2] overflow-hidden bg-[#f0eee9]">
      {visibleItems.length ? (
        <div className={cn(
          'absolute inset-0 grid gap-1.5 p-2.5 sm:gap-2 sm:p-3',
          visibleItems.length === 3 ? 'grid-cols-3 grid-rows-1' :
            visibleItems.length <= 2 ? 'grid-cols-2 grid-rows-1' : 'grid-cols-2 grid-rows-2',
        )}>
          {visibleItems.map((item, idx) => (
            <div
              key={`${item.id}-${idx}`}
              className={cn(
                'relative min-h-0 overflow-hidden rounded-xl bg-white/90',
                visibleItems.length === 1 && 'col-span-2 row-span-1',
              )}
            >
              {item.thumbnail_url || item.image_url ? (
                <Image
                  src={(item.thumbnail_url || item.image_url)!}
                  alt={item.name || typeLabel(item.type)}
                  fill
                  className="object-contain p-1.5 transition-transform duration-500 group-hover:scale-[1.02] sm:p-2.5"
                  sizes="(max-width: 640px) 90vw, (max-width: 1280px) 45vw, 30vw"
                  loading="lazy"
                />
              ) : (
                <div className="flex h-full items-center justify-center text-muted-foreground">
                  <span className="text-xs">{typeLabel(item.type)}</span>
                </div>
              )}
            </div>
          ))}
          {overflow > 0 && (
            <div className="absolute bottom-5 right-5 flex h-8 min-w-8 items-center justify-center rounded-full bg-white/90 px-2 text-xs font-semibold text-foreground shadow-sm">
              +{overflow}
            </div>
          )}
        </div>
      ) : (
        <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-muted-foreground">
          <Shirt className="h-8 w-8 opacity-50" />
          <span className="text-xs">{to('detail.items', { count: 0 })}</span>
        </div>
      )}
    </div>
  );

  if (collectionActions) {
    const hasBeenWorn = worn || (outfit.wear_count ?? 0) > 0 || !!outfit.feedback?.worn_at;
    return (
      <Card className={cn(
        'group overflow-hidden rounded-3xl border-border/60 bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl',
        selectMode && selected && 'ring-2 ring-primary ring-offset-2',
        selectMode && !selected && 'hover:ring-2 hover:ring-primary/30',
      )}>
        <CardContent className="p-0">
          <div className="relative">
            {selectMode ? (
              <button
                type="button"
                aria-label={`Select ${getTitle(outfit)}`}
                aria-pressed={!!selected}
                onClick={() => onSelect?.(outfit.id, !selected)}
                className="block w-full overflow-hidden rounded-t-3xl text-left"
              >
                {preview}
              </button>
            ) : (
              <Link href={`/dashboard/outfits/${outfit.id}`} aria-label={getTitle(outfit)} className="block overflow-hidden rounded-t-3xl">
                {preview}
              </Link>
            )}
            {selectMode && (
              <div className="absolute left-4 top-4 z-10 rounded-full bg-white/90 p-1 shadow-sm backdrop-blur-sm" onClick={handleCheckboxClick}>
                <Checkbox
                  checked={!!selected}
                  onCheckedChange={(checked) => onSelect?.(outfit.id, checked === true)}
                  className="h-5 w-5 border-2"
                  aria-label={`Select ${getTitle(outfit)}`}
                />
              </div>
            )}
            {selected && (
              <div className="absolute right-14 top-4 z-10 inline-flex items-center gap-1 rounded-full bg-primary px-2.5 py-1 text-[11px] font-medium text-primary-foreground shadow-sm">
                <Check className="h-3 w-3" />
                {t('selected')}
              </div>
            )}
            {badge && (
              <div className={cn('absolute bottom-4 left-4 inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium shadow-sm backdrop-blur-sm', badge.className)}>
                {badge.icon}<span>{badge.label}</span>
              </div>
            )}
            <AlertDialog open={deleteOpen} onOpenChange={setDeleteOpen}>
              <AlertDialogTrigger asChild>
                <button
                  type="button"
                  aria-label={tc('delete')}
                  title={tc('delete')}
                  disabled={deleting}
                  onClick={(event) => { event.preventDefault(); event.stopPropagation(); }}
                  className="absolute right-4 top-4 z-10 inline-flex h-10 w-10 items-center justify-center rounded-full border border-black/5 bg-white/95 text-foreground shadow-sm transition-colors hover:bg-destructive hover:text-white focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
                >
                  {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                </button>
              </AlertDialogTrigger>
              <AlertDialogContent onClick={(event) => event.stopPropagation()}>
                <AlertDialogHeader>
                  <AlertDialogTitle>{to('collection.deleteTitle')}</AlertDialogTitle>
                  <AlertDialogDescription>{to('collection.deleteDescription')}</AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>{tc('cancel')}</AlertDialogCancel>
                  <AlertDialogAction
                    className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                    disabled={deleting}
                    onClick={async (event) => {
                      event.preventDefault();
                      await onDelete?.(outfit);
                      setDeleteOpen(false);
                    }}
                  >
                    {deleting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                    {to('collection.deleteOutfit')}
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          </div>
          <div className="space-y-3 p-4 sm:p-5">
            <Link href={`/dashboard/outfits/${outfit.id}`} className="block min-w-0 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
              <h3 className="truncate font-serif text-xl font-semibold tracking-tight transition-colors group-hover:text-primary">
                {getTitle(outfit)}
              </h3>
              <div className="mt-2 flex min-w-0 items-center justify-between gap-2 text-xs text-muted-foreground">
                <span className="truncate">{occasionLabel(outfit.occasion)}</span>
                <span className="shrink-0">{getMetaLabel(outfit, t, locale, getUserToday())}</span>
              </div>
            </Link>
            <div className="flex items-center justify-between border-t border-border/60 pt-3">
              <span className="text-xs text-muted-foreground">{to('collection.garmentCount', { count: outfit.items.length })}</span>
              <div className="flex items-center gap-1">
              {favoriteButton}
              {hasBeenWorn ? (
                <span className="inline-flex h-10 items-center gap-1.5 rounded-full bg-emerald-50 px-4 text-sm font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
                  <Check className="h-4 w-4" />{to('collection.worn')}
                </span>
              ) : (
                <Button
                  type="button"
                  disabled={wearing || deleting}
                  onClick={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    onMarkWorn?.(outfit);
                  }}
                  className="h-10 rounded-full px-5"
                >
                  {wearing ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
                  {to('collection.woreIt')}
                </Button>
              )}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  const content = (
    <Card
      className={cn(
        'overflow-hidden transition-all hover:shadow-md',
        handleCardClick && 'cursor-pointer',
        selectMode && selected && 'ring-2 ring-primary shadow-md ring-offset-1',
        selectMode && !selected && 'hover:ring-2 hover:ring-primary/30'
      )}
      onClick={handleCardClick}
      aria-pressed={selectMode ? !!selected : undefined}
    >
      <CardContent className="p-0">
        <div className="relative">
          {preview}
          {selectMode && (
            <div
              className="absolute top-2 left-2 z-10 rounded-full bg-background/85 p-1 shadow-sm backdrop-blur-sm"
              onClick={handleCheckboxClick}
            >
              <Checkbox
                checked={!!selected}
                onCheckedChange={(checked) => onSelect?.(outfit.id, checked === true)}
                className="h-5 w-5 border-2"
                aria-label={`Select ${getTitle(outfit)}`}
              />
            </div>
          )}
          {selected && (
            <div className="absolute left-12 top-2 z-10 inline-flex items-center gap-1 rounded-full bg-primary px-2 py-1 text-[10px] font-medium text-primary-foreground shadow-sm">
              <Check className="h-3 w-3" />
              {t('selected')}
            </div>
          )}
          {badge && (
            <div
              className={cn(
                'absolute top-2 right-2 inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium',
                badge.className
              )}
            >
              {badge.icon}
              <span>{badge.label}</span>
            </div>
          )}
        </div>
        <div className="p-3 space-y-1">
          <h3 className="text-sm font-semibold leading-tight truncate">
            {getTitle(outfit)}
          </h3>
          <div className="flex items-center justify-between gap-2 text-xs text-muted-foreground">
            <Badge variant="outline" className="shrink-0 capitalize">
              {occasionLabel(outfit.occasion)}
            </Badge>
            <div className="flex min-w-0 items-center gap-1">
              <span className="truncate">{getMetaLabel(outfit, t, locale, getUserToday())}</span>
              {favoriteButton}
            </div>
          </div>
        </div>
      </CardContent>
    </Card>
  );

  if (selectMode || onClick) return content;
  return (
    <Link href={`/dashboard/outfits/${outfit.id}`} className="block">
      {content}
    </Link>
  );
}
