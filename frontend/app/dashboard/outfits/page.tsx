'use client';

import { Suspense, useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { List as ListIcon, CalendarDays, Plus, CheckSquare, Sparkles } from 'lucide-react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Skeleton } from '@/components/ui/skeleton';
import { OutfitCard } from '@/components/outfits/outfit-card';
import { OutfitCalendar } from '@/components/outfit-calendar';
import { BulkActionToolbar, BulkSelection } from '@/components/bulk-action-toolbar';
import {
  useBulkDeleteOutfits,
  useCalendarOutfits,
  useDeleteOutfit,
  useInfiniteOutfits,
  useOutfits,
  useSetOutfitFavorite,
  useSubmitFeedback,
  type BulkOutfitOperationParams,
  type Outfit,
  type OutfitFilters,
} from '@/lib/hooks/use-outfits';
import { cn, formatDateKey, formatShortDate, parseDateString } from '@/lib/utils';
import { useUserToday } from '@/lib/hooks/use-user';
import { GRID_PAGE_SIZE } from '@/lib/pagination';

interface MonthRef {
  year: number;
  month: number;
}

function formatMonthParam(ref: MonthRef): string {
  return `${ref.year}-${String(ref.month).padStart(2, '0')}`;
}

function parseMonthParam(val: string | null): MonthRef | null {
  if (!val) return null;
  const [y, m] = val.split('-').map(Number);
  if (!y || !m || m < 1 || m > 12) return null;
  return { year: y, month: m };
}

function shiftMonth(ref: MonthRef, delta: number): MonthRef {
  const d = new Date(ref.year, ref.month - 1 + delta, 1);
  return { year: d.getFullYear(), month: d.getMonth() + 1 };
}

function outfitDateSet(outfits: Outfit[]): Set<string> {
  const set = new Set<string>();
  for (const o of outfits) {
    if (o.scheduled_for) set.add(o.scheduled_for);
  }
  return set;
}

function outfitsByDate(outfits: Outfit[]): Map<string, Outfit[]> {
  const map = new Map<string, Outfit[]>();
  for (const o of outfits) {
    if (!o.scheduled_for) continue;
    const arr = map.get(o.scheduled_for) ?? [];
    arr.push(o);
    map.set(o.scheduled_for, arr);
  }
  return map;
}

type FilterChip = 'all' | 'favorites' | 'lookbook' | 'not-worn' | 'worn';

type ViewMode = 'list' | 'calendar';

const FILTER_CHIPS: FilterChip[] = ['all', 'favorites', 'lookbook', 'not-worn', 'worn'];

const CHIP_KEYS: Record<FilterChip, string> = {
  all: 'filters.all',
  favorites: 'filters.favorite',
  lookbook: 'filters.lookbook',
  'not-worn': 'filters.notWorn',
  worn: 'filters.worn',
};

const EMPTY_KEYS: Record<FilterChip, string> = {
  all: 'empty.all',
  favorites: 'empty.favorite',
  lookbook: 'empty.favorites',
  'not-worn': 'empty.notWorn',
  worn: 'empty.worn',
};

function chipToFilters(chip: FilterChip): OutfitFilters {
  switch (chip) {
    case 'favorites':
      return { favorite: true };
    case 'lookbook':
      return { is_lookbook: true };
    case 'not-worn':
      return { not_worn: true };
    case 'worn':
      return { worn: true };
    case 'all':
    default:
      return {};
  }
}

function OutfitsPageContent() {
  const t = useTranslations('outfits');
  const tc = useTranslations('common');
  const locale = useLocale();
  const router = useRouter();
  const searchParams = useSearchParams();
  const rawFilter = (searchParams.get('filter') as FilterChip) || 'all';
  const urlView: ViewMode = searchParams.get('view') === 'calendar' ? 'calendar' : 'list';
  const chip: FilterChip = FILTER_CHIPS.includes(rawFilter) ? rawFilter : 'all';
  const view: ViewMode = urlView;
  const urlMonth = parseMonthParam(searchParams.get('month'));

  const [wearingId, setWearingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [favoritingId, setFavoritingId] = useState<string | null>(null);
  const [wornOverrides, setWornOverrides] = useState<Set<string>>(new Set());
  const todayKey = useUserToday()();
  // Null until the user or URL picks a month, so that the calendar follows the profile timezone
  // once it loads instead of freezing on the browser's month from the first render.
  const [pickedMonth, setPickedMonth] = useState<MonthRef | null>(urlMonth);
  const monthRef = useMemo<MonthRef>(() => {
    if (pickedMonth) return pickedMonth;
    const today = parseDateString(todayKey);
    return { year: today.getFullYear(), month: today.getMonth() + 1 };
  }, [pickedMonth, todayKey]);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [selectMode, setSelectMode] = useState(false);
  const [selection, setSelection] = useState<BulkSelection>({
    mode: 'none',
    selectedIds: new Set(),
    excludedIds: new Set(),
  });

  useEffect(() => {
    if (urlMonth && (urlMonth.year !== monthRef.year || urlMonth.month !== monthRef.month)) {
      setPickedMonth(urlMonth);
    }
  }, [urlMonth, monthRef.year, monthRef.month]);

  const filters = useMemo(() => chipToFilters(chip), [chip]);
  const listQuery = useInfiniteOutfits(filters, GRID_PAGE_SIZE);
  const bulkDeleteOutfits = useBulkDeleteOutfits();
  const deleteOutfit = useDeleteOutfit();
  const setFavorite = useSetOutfitFavorite();
  const submitFeedback = useSubmitFeedback();
  const savedOutfitsQuery = useOutfits({}, 1, 1);

  // Clear selection when filters change, but not when another page loads, so that a selection
  // can span loaded pages.
  useEffect(() => {
    setSelection({ mode: 'none', selectedIds: new Set(), excludedIds: new Set() });
  }, [chip]);

  useEffect(() => {
    if (view === 'calendar') {
      setSelectMode(false);
    }
  }, [view]);

  const calendarQuery = useCalendarOutfits(monthRef.year, monthRef.month);

  const updateQuery = useCallback(
    (next: {
      filter?: FilterChip;
      view?: ViewMode;
      month?: MonthRef | null;
    }) => {
      const params = new URLSearchParams(searchParams.toString());

      if ('filter' in next) {
        if (!next.filter || next.filter === 'all') {
          params.delete('filter');
        } else {
          params.set('filter', next.filter);
        }
      }

      if ('view' in next) {
        if (!next.view || next.view === 'list') {
          params.delete('view');
        } else {
          params.set('view', next.view);
        }
      }

      if ('month' in next) {
        if (!next.month) {
          params.delete('month');
        } else {
          params.set('month', formatMonthParam(next.month));
        }
      }

      router.replace(
        `/dashboard/outfits${params.toString() ? `?${params}` : ''}`,
      );
    },
    [router, searchParams],
  );

  const handleChipClick = (next: FilterChip) => {
    const params = new URLSearchParams(searchParams.toString());
    if (next === 'all') {
      params.delete('filter');
    } else {
      params.set('filter', next);
    }
    setSelectedDate(null);
    router.replace(
      `/dashboard/outfits${params.toString() ? `?${params}` : ''}`,
    );
  };

  const handleViewChange = (next: ViewMode) => {
    setSelectedDate(null);
    const params = new URLSearchParams(searchParams.toString());
    if (next === 'calendar') {
      params.set('view', 'calendar');
      if (params.get('filter') === 'my-looks') {
        params.delete('filter');
      }
    } else {
      params.delete('view');
    }
    router.replace(
      `/dashboard/outfits${params.toString() ? `?${params}` : ''}`,
    );
  };

  const handleMonthChange = (year: number, month: number) => {
    const nextRef = { year, month };
    setPickedMonth(nextRef);
    setSelectedDate(null);
    updateQuery({ month: nextRef });
  };

  const handleShiftMonth = (delta: number) => {
    const nextRef = shiftMonth(monthRef, delta);
    setPickedMonth(nextRef);
    setSelectedDate(null);
    updateQuery({ month: nextRef });
  };

  const calendarOutfits: Outfit[] = calendarQuery.data?.outfits ?? [];
  const dateSet = useMemo(() => outfitDateSet(calendarOutfits), [calendarOutfits]);
  const dateMap = useMemo(() => outfitsByDate(calendarOutfits), [calendarOutfits]);
  const selectedDayOutfits: Outfit[] = selectedDate
    ? dateMap.get(selectedDate) ?? []
    : [];

  const outfits = useMemo(
    () => listQuery.data?.pages.flatMap((page) => page.outfits) ?? [],
    [listQuery.data],
  );
  const total = listQuery.data?.pages[0]?.total ?? 0;
  const savedTotal = savedOutfitsQuery.data?.total ?? total;
  const listLoading = listQuery.isLoading;
  const listError = listQuery.isError;
  const calendarLoading = calendarQuery.isLoading;
  const calendarError = calendarQuery.isError;

  const handleToggleSelectMode = () => {
    setSelectMode((prev) => {
      if (prev) {
        setSelection({ mode: 'none', selectedIds: new Set(), excludedIds: new Set() });
      }
      return !prev;
    });
  };

  const handleSelect = (id: string, checked: boolean) => {
    setSelection((prev) => {
      if (prev.mode === 'all') {
        const next = new Set(prev.excludedIds);
        if (checked) {
          next.delete(id);
        } else {
          next.add(id);
        }
        return { ...prev, excludedIds: next };
      }
      const next = new Set(prev.selectedIds);
      if (checked) {
        next.add(id);
      } else {
        next.delete(id);
      }
      return { mode: next.size > 0 ? 'some' : 'none', selectedIds: next, excludedIds: new Set() };
    });
  };

  const handleSelectPage = () => {
    setSelection((prev) => {
      const pageFullySelected =
        (prev.mode === 'all' && prev.excludedIds.size === 0) ||
        (prev.mode === 'some' && prev.selectedIds.size === outfits.length && outfits.length > 0);
      if (pageFullySelected) {
        return { mode: 'none', selectedIds: new Set(), excludedIds: new Set() };
      }
      return { mode: 'some', selectedIds: new Set(outfits.map((o) => o.id)), excludedIds: new Set() };
    });
  };

  const handleSelectAllMatching = () => {
    setSelection({ mode: 'all', selectedIds: new Set(), excludedIds: new Set() });
  };

  const handleClearSelection = () => {
    setSelection({ mode: 'none', selectedIds: new Set(), excludedIds: new Set() });
  };

  const getBulkParams = (): BulkOutfitOperationParams => {
    if (selection.mode === 'all') {
      return {
        select_all: true,
        excluded_ids: Array.from(selection.excludedIds),
        filters,
      };
    }
    return { outfit_ids: Array.from(selection.selectedIds) };
  };

  const handleBulkDelete = async () => {
    const params = getBulkParams();
    try {
      const result = await bulkDeleteOutfits.mutateAsync(params);
      toast.success(t('bulkActions.deleteSuccess', { count: result.deleted }));
      if (result.failed > 0) {
        toast.error(t('bulkActions.deletePartialFailed', { count: result.failed }));
      }
      handleClearSelection();
    } catch {
      toast.error(t('bulkActions.deleteError'));
    }
  };

  const handleMarkWorn = async (outfit: Outfit) => {
    if (wearingId || wornOverrides.has(outfit.id) || outfit.feedback?.worn_at || (outfit.wear_count ?? 0) > 0) return;
    setWearingId(outfit.id);
    try {
      await submitFeedback.mutateAsync({ outfitId: outfit.id, feedback: { worn: true } });
      setWornOverrides((previous) => new Set(previous).add(outfit.id));
      toast.success(t('collection.wearSuccess'));
    } catch {
      toast.error(t('collection.wearError'));
    } finally {
      setWearingId(null);
    }
  };

  const handleDeleteOutfit = async (outfit: Outfit) => {
    setDeletingId(outfit.id);
    try {
      await deleteOutfit.mutateAsync(outfit.id);
      toast.success(t('detail.deleted'));
    } catch {
      toast.error(t('detail.deleteError'));
    } finally {
      setDeletingId(null);
    }
  };

  const handleToggleFavorite = async (outfit: Outfit) => {
    const favorite = !outfit.favorite;
    setFavoritingId(outfit.id);
    try {
      await setFavorite.mutateAsync({ outfitId: outfit.id, favorite });
      toast.success(t(favorite ? 'favorite.added' : 'favorite.removed'));
    } catch {
      toast.error(t('favorite.error'));
    } finally {
      setFavoritingId(null);
    }
  };

  return (
    <div className="space-y-6 sm:space-y-8">
      <section className="relative isolate overflow-hidden rounded-[2rem] border border-border/50 bg-[linear-gradient(125deg,#f4f1eb_5%,#efedf2_100%)] p-5 shadow-sm dark:bg-[linear-gradient(125deg,#211f1c_5%,#29252e_100%)] sm:p-8 lg:p-10">
        <div aria-hidden className="pointer-events-none absolute -right-12 -top-16 -z-10 h-56 w-56 rounded-full bg-primary/10 blur-3xl sm:h-72 sm:w-72" />
        <div className="flex flex-col justify-between gap-6 sm:flex-row sm:items-end">
          <div className="max-w-2xl">
            <span className="eyebrow mb-3 inline-flex items-center gap-2 text-muted-foreground">
              <Sparkles className="h-3.5 w-3.5 text-primary" />Wearmix · Your style archive
            </span>
            <h1 className="font-serif text-4xl font-semibold tracking-tight text-foreground sm:text-5xl">{t('collection.title')}</h1>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground sm:text-base">{t('collection.subtitle')}</p>
            <p className="mt-4 text-sm font-medium text-foreground/80">{t('totalCount', { count: savedTotal })}</p>
          </div>
          <Button asChild className="h-12 w-full rounded-full px-6 shadow-sm sm:w-auto">
            <Link href="/dashboard/outfits/new">
              <Plus className="mr-2 h-4 w-4" />{t('newOutfit')}
            </Link>
          </Button>
        </div>
      </section>

      <section className="space-y-4 rounded-3xl border border-border/60 bg-card p-4 shadow-sm sm:p-5">
        {view === 'list' && (
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label={t('collection.filterLabel')}>
            {FILTER_CHIPS.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => handleChipClick(c)}
                aria-pressed={chip === c}
                className={cn(
                  'inline-flex min-h-10 items-center rounded-full border px-4 text-sm font-medium transition-all duration-200',
                  chip === c
                    ? 'border-foreground bg-foreground text-background shadow-sm'
                    : 'border-border bg-background text-muted-foreground hover:border-foreground/40 hover:text-foreground',
                )}
              >
                {t(CHIP_KEYS[c])}
              </button>
            ))}
            {listQuery.data && <span className="ml-1 text-xs text-muted-foreground">{t('collection.showingCount', { count: total })}</span>}
            <div className="ml-auto flex w-full flex-wrap items-center gap-2 sm:w-auto">
              <div className="inline-flex overflow-hidden rounded-full border border-border/70" role="group" aria-label={t('viewToggle')}>
                <button type="button" onClick={() => handleViewChange('list')} aria-pressed={view === 'list'} className={cn('inline-flex h-10 items-center gap-1.5 px-3 text-sm transition-colors', view === 'list' ? 'bg-foreground text-background' : 'bg-background text-muted-foreground hover:text-foreground')}>
                  <ListIcon className="h-4 w-4" /><span className="sr-only sm:not-sr-only">{t('viewList')}</span>
                </button>
                <button type="button" onClick={() => handleViewChange('calendar')} aria-pressed={false} className="inline-flex h-10 items-center gap-1.5 border-l border-border/70 bg-background px-3 text-sm text-muted-foreground transition-colors hover:text-foreground">
                  <CalendarDays className="h-4 w-4" /><span className="sr-only sm:not-sr-only">{t('viewCalendar')}</span>
                </button>
              </div>
              {view === 'list' && (
                <Button variant={selectMode ? 'secondary' : 'outline'} onClick={handleToggleSelectMode} className="h-10 rounded-full px-4">
                  <CheckSquare className="mr-2 h-4 w-4" />{selectMode ? tc('cancel') : t('bulkActions.select')}
                </Button>
              )}
            </div>
          </div>
        )}

        {view === 'calendar' && (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-muted-foreground">{t('collection.calendarDescription')}</p>
            <div className="inline-flex overflow-hidden rounded-full border border-border/70" role="group" aria-label={t('viewToggle')}>
              <button type="button" onClick={() => handleViewChange('list')} className="inline-flex h-10 items-center gap-2 px-4 text-sm text-muted-foreground hover:text-foreground"><ListIcon className="h-4 w-4" />{t('viewList')}</button>
              <button type="button" aria-pressed className="inline-flex h-10 items-center gap-2 border-l border-border/70 bg-foreground px-4 text-sm text-background"><CalendarDays className="h-4 w-4" />{t('viewCalendar')}</button>
            </div>
          </div>
        )}
      </section>

      {view === 'list' ? (
        <>
          {listError ? (
            <div className="text-center py-8 text-destructive">{t('loadError')}</div>
          ) : listLoading ? (
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="aspect-[5/4] rounded-lg" />
              ))}
            </div>
          ) : outfits.length === 0 ? (
            <div className="flex min-h-72 flex-col items-center justify-center rounded-3xl border border-dashed border-border/70 bg-card/50 px-6 py-14 text-center">
              <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-full bg-primary/10 text-primary"><Sparkles className="h-6 w-6" /></div>
              <h2 className="font-serif text-2xl font-semibold">{savedTotal === 0 && chip === 'all' ? t('collection.emptyTitle') : t(EMPTY_KEYS[chip])}</h2>
              <p className="mt-2 max-w-sm text-sm leading-relaxed text-muted-foreground">{savedTotal === 0 && chip === 'all' ? t('collection.emptyDescription') : t('collection.noFiltered')}</p>
              {savedTotal === 0 && chip === 'all' && (
                <Button asChild className="mt-6 rounded-full px-5"><Link href="/dashboard/outfits/new"><Plus className="mr-2 h-4 w-4" />{t('newOutfit')}</Link></Button>
              )}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {outfits.map((outfit) => {
                  const isSelected = selection.mode === 'all'
                    ? !selection.excludedIds.has(outfit.id)
                    : selection.selectedIds.has(outfit.id);
                  return (
                    <OutfitCard
                      key={outfit.id}
                      outfit={outfit}
                      selectMode={selectMode}
                      selected={isSelected}
                      onSelect={handleSelect}
                      collectionActions
                      worn={wornOverrides.has(outfit.id)}
                      wearing={wearingId === outfit.id}
                      deleting={deletingId === outfit.id}
                      favoriting={favoritingId === outfit.id}
                      onMarkWorn={handleMarkWorn}
                      onDelete={handleDeleteOutfit}
                      onToggleFavorite={handleToggleFavorite}
                    />
                  );
                })}
              </div>
              {listQuery.hasNextPage && (
                <div className="flex justify-center pt-4">
                  <Button
                    variant="outline"
                    onClick={() => listQuery.fetchNextPage()}
                    disabled={listQuery.isFetchingNextPage}
                  >
                    {t('loadMore')}
                  </Button>
                </div>
              )}
            </>
          )}
        </>
      ) : (
        <div className="grid lg:grid-cols-[360px_1fr] gap-6">
          <Card className="h-fit">
            <CardContent className="p-4">
              {calendarLoading ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between mb-4">
                    <Skeleton className="h-8 w-8" />
                    <Skeleton className="h-6 w-32" />
                    <Skeleton className="h-8 w-8" />
                  </div>
                  <div className="grid grid-cols-7 gap-1">
                    {Array.from({ length: 35 }).map((_, i) => (
                      <Skeleton key={i} className="h-10 w-full rounded-md" />
                    ))}
                  </div>
                </div>
              ) : (
                <OutfitCalendar
                  year={monthRef.year}
                  month={monthRef.month}
                  outfits={calendarOutfits}
                  selectedDate={selectedDate ? parseDateString(selectedDate) : null}
                  onSelectDate={(d: Date) => setSelectedDate(formatDateKey(d))}
                  onMonthChange={handleMonthChange}
                />
              )}
            </CardContent>
          </Card>

          <div className="space-y-4">
            {calendarError ? (
              <div className="text-center py-8 text-destructive">{t('loadError')}</div>
            ) : calendarLoading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="aspect-[5/4] rounded-lg" />
                ))}
              </div>
            ) : selectedDate && selectedDayOutfits.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-8 px-4 text-center">
                <CalendarDays className="h-8 w-8 text-muted-foreground mb-2" />
                <p className="text-sm text-muted-foreground">
                  {t('calendar.noOutfitsOnDay')}
                </p>
              </div>
            ) : (
              <>
                {selectedDate && (
                  <div className="border-b pb-3">
                    <h2 className="text-lg font-semibold">
                      {formatShortDate(selectedDate, locale)}
                    </h2>
                    <p className="text-sm text-muted-foreground">
                      {t('calendar.outfitCount', { count: selectedDayOutfits.length })}
                    </p>
                  </div>
                )}
                {!selectedDate && (
                  <p className="text-sm text-muted-foreground">
                    {t('calendar.monthlyCount', { count: calendarOutfits.length })}
                  </p>
                )}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {(selectedDate ? selectedDayOutfits : calendarOutfits).map((outfit) => (
                    <OutfitCard
                      key={outfit.id}
                      outfit={outfit}
                      favoriting={favoritingId === outfit.id}
                      onToggleFavorite={handleToggleFavorite}
                    />
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {selectMode && (
        <BulkActionToolbar
          selection={selection}
          totalItems={total}
          pageItems={outfits.length}
          onSelectAll={handleSelectPage}
          onSelectAllMatching={handleSelectAllMatching}
          onClear={handleClearSelection}
          onDelete={handleBulkDelete}
          isDeleting={bulkDeleteOutfits.isPending}
          variant="outfits"
        />
      )}
    </div>
  );
}

export default function OutfitsPage() {
  return (
    <Suspense
      fallback={
        <div className="space-y-6">
          <Skeleton className="h-10 w-48" />
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="aspect-[5/4] rounded-lg" />
            ))}
          </div>
        </div>
      }
    >
      <OutfitsPageContent />
    </Suspense>
  );
}
