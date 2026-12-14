'use client';

import { X, Trash2, RefreshCw, Loader2, CheckSquare, Square, MinusSquare, ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, RotateCcw, RotateCw, Eraser, Download } from 'lucide-react';
import { Button } from '@/components/ui/button';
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
import { useTranslations } from 'next-intl';

export interface BulkSelection {
  mode: 'none' | 'some' | 'all';
  selectedIds: Set<string>;    // Used when mode is 'some'
  excludedIds: Set<string>;    // Used when mode is 'all'
}

export type BulkDeleteVariant = 'items' | 'outfits';

interface BulkActionToolbarProps {
  selection: BulkSelection;
  totalItems: number;
  pageItems: number;
  onSelectAll: () => void;
  onSelectAllMatching: () => void;
  onClear: () => void;
  onDelete: () => void;
  onReanalyze?: () => void;
  onRotate?: (direction: 'cw' | 'ccw') => void;
  onRemoveBackground?: () => void;
  onExport?: () => void;
  isDeleting?: boolean;
  isReanalyzing?: boolean;
  isRotating?: boolean;
  isRemovingBackground?: boolean;
  variant?: BulkDeleteVariant;
  pagination?: BulkToolbarPagination;
}

export interface BulkToolbarPagination {
  page: number;
  pageSize: number;
  onPageChange: (page: number) => void;
}

export function BulkActionToolbar({
  selection,
  totalItems,
  pageItems,
  onSelectAll,
  onSelectAllMatching,
  onClear,
  onDelete,
  onReanalyze,
  onRotate,
  onRemoveBackground,
  onExport,
  isDeleting = false,
  isReanalyzing = false,
  isRotating = false,
  isRemovingBackground = false,
  variant = 'items',
  pagination,
}: BulkActionToolbarProps) {
  const t = useTranslations('common');
  const tWardrobe = useTranslations('wardrobe');
  const tOutfits = useTranslations('outfits');
  // Each variant carries a whole delete sentence so that gendered and case-inflected
  // languages are never handed a bare noun to splice into English grammar.
  const tDelete = variant === 'outfits' ? tOutfits : tWardrobe;

  const selectedCount = selection.mode === 'all'
    ? totalItems - selection.excludedIds.size
    : selection.selectedIds.size;

  // Determine checkbox state
  const isAllSelected =
    (selection.mode === 'all' && selection.excludedIds.size === 0) ||
    (selection.mode === 'some' && selection.selectedIds.size === pageItems && pageItems > 0);
  const isPartiallySelected = selection.mode === 'all'
    ? selection.excludedIds.size > 0
    : selection.selectedIds.size > 0 && selection.selectedIds.size < pageItems;
  const hasSelection = selectedCount > 0;
  const canSelectAllMatching =
    selection.mode === 'some' && selection.selectedIds.size === pageItems && pageItems > 0 && pageItems < totalItems;

  const totalPages = pagination ? Math.ceil(totalItems / pagination.pageSize) : 0;

  return (
    <div className="fixed inset-x-2 bottom-20 z-50 rounded-2xl border border-border/80 bg-card/95 px-3 py-3 shadow-[0_12px_36px_hsl(28_20%_15%/0.16)] backdrop-blur-md sm:inset-x-auto sm:left-1/2 sm:bottom-6 sm:w-[min(calc(100vw-2rem),900px)] sm:-translate-x-1/2 sm:px-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-2 sm:gap-3">
          <button
            type="button"
            className="flex h-11 shrink-0 items-center gap-2 rounded-xl border border-border/70 bg-background/60 px-2.5 text-sm font-medium active:scale-[0.98] sm:h-auto sm:border-0 sm:bg-transparent"
            onClick={onSelectAll}
            aria-pressed={isAllSelected}
            aria-label={t('selectAll')}
          >
            {isAllSelected ? (
              <CheckSquare className="h-5 w-5 text-primary" />
            ) : isPartiallySelected ? (
              <MinusSquare className="h-5 w-5 text-primary" />
            ) : (
              <Square className="h-5 w-5 text-muted-foreground" />
            )}
            <span className="hidden text-sm font-medium whitespace-nowrap sm:inline">{t('bulkActions.selectPage')}</span>
          </button>

          <div className="h-6 w-px shrink-0 bg-border" />

          <div className="min-w-0 flex-1">
            <div className="flex items-center gap-2">
              <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-full bg-primary/10 px-2 text-xs font-semibold text-primary">
                {selectedCount}
              </span>
              <span className="truncate text-sm font-semibold text-foreground">
                {selectedCount === 0 ? t('bulkActions.noneSelected') : t('selected', { count: selectedCount })}
              </span>
            </div>
            <p className="mt-0.5 truncate text-[11px] text-muted-foreground sm:text-xs">
              {selection.mode === 'all' && selection.excludedIds.size > 0
                ? t('bulkActions.allExcept', { count: selection.excludedIds.size })
                : selection.mode === 'all'
                  ? t('bulkActions.allSelected', { count: totalItems })
                  : hasSelection
                    ? t('bulkActions.selectionReady')
                    : t('bulkActions.selectionHint')}
            </p>
          </div>

          {canSelectAllMatching && (
            <Button
              variant="link"
              size="sm"
              className="hidden h-9 shrink-0 px-1 text-xs sm:inline-flex"
              onClick={onSelectAllMatching}
            >
              {t('bulkActions.selectAllMatching', { count: totalItems })}
            </Button>
          )}
        </div>

        {canSelectAllMatching && (
          <Button
            variant="link"
            size="sm"
            className="-mt-1 h-7 shrink-0 px-0 text-xs sm:hidden"
            onClick={onSelectAllMatching}
          >
            {t('bulkActions.selectAllMatching', { count: totalItems })}
          </Button>
        )}

        <div className="grid grid-cols-4 gap-2 sm:flex sm:items-center sm:justify-end sm:gap-1.5">
          {hasSelection ? (
            <>
              {onReanalyze && (
                <Button
                  variant="outline"
                  size="sm"
                  className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                  onClick={onReanalyze}
                  disabled={isReanalyzing}
                  aria-label={t('bulkActions.reanalyze')}
                  title={t('bulkActions.reanalyze')}
                >
                  {isReanalyzing ? <Loader2 className="h-5 w-5 animate-spin sm:h-4 sm:w-4" /> : <RefreshCw className="h-5 w-5 sm:h-4 sm:w-4" />}
                  <span className="sm:hidden">{t('bulkActions.reanalyzeShort')}</span>
                </Button>
              )}
              {onRotate && (
                <>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                    onClick={() => onRotate('ccw')}
                    disabled={isRotating}
                    aria-label={t('bulkActions.rotateCcw')}
                    title={t('bulkActions.rotateCcw')}
                  >
                    {isRotating ? <Loader2 className="h-5 w-5 animate-spin sm:h-4 sm:w-4" /> : <RotateCcw className="h-5 w-5 sm:h-4 sm:w-4" />}
                    <span className="sm:hidden">{t('bulkActions.rotateCcwShort')}</span>
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                    onClick={() => onRotate('cw')}
                    disabled={isRotating}
                    aria-label={t('bulkActions.rotateCw')}
                    title={t('bulkActions.rotateCw')}
                  >
                    {isRotating ? <Loader2 className="h-5 w-5 animate-spin sm:h-4 sm:w-4" /> : <RotateCw className="h-5 w-5 sm:h-4 sm:w-4" />}
                    <span className="sm:hidden">{t('bulkActions.rotateCwShort')}</span>
                  </Button>
                </>
              )}
              {onRemoveBackground && (
                <AlertDialog>
                  <AlertDialogTrigger asChild>
                    <Button
                      variant="outline"
                      size="sm"
                      className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                      disabled={isRemovingBackground}
                      aria-label={t('bulkActions.removeBackground')}
                      title={t('bulkActions.removeBackground')}
                    >
                      {isRemovingBackground ? <Loader2 className="h-5 w-5 animate-spin sm:h-4 sm:w-4" /> : <Eraser className="h-5 w-5 sm:h-4 sm:w-4" />}
                      <span className="sm:hidden">{t('bulkActions.removeBackgroundShort')}</span>
                    </Button>
                  </AlertDialogTrigger>
                  <AlertDialogContent>
                    <AlertDialogHeader>
                      <AlertDialogTitle>
                        {tWardrobe('bulkActions.removeBackgroundConfirmTitle', { count: selectedCount })}
                      </AlertDialogTitle>
                      <AlertDialogDescription>
                        {tWardrobe('bulkActions.removeBackgroundConfirmDescription', {
                          count: selectedCount,
                        })}
                      </AlertDialogDescription>
                    </AlertDialogHeader>
                    <AlertDialogFooter>
                      <AlertDialogCancel>{t('cancel')}</AlertDialogCancel>
                      <AlertDialogAction onClick={onRemoveBackground}>
                        {t('confirm')}
                      </AlertDialogAction>
                    </AlertDialogFooter>
                  </AlertDialogContent>
                </AlertDialog>
              )}
              {onExport && (
                <Button
                  variant="outline"
                  size="sm"
                  className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                  onClick={onExport}
                  aria-label={tWardrobe('actions.export')}
                  title={tWardrobe('actions.export')}
                >
                  <Download className="h-5 w-5 sm:h-4 sm:w-4" />
                  <span className="sm:hidden">{t('bulkActions.exportShort')}</span>
                </Button>
              )}
              <AlertDialog>
                <AlertDialogTrigger asChild>
                  <Button
                    variant="destructive"
                    size="sm"
                    className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                    disabled={isDeleting}
                    aria-label={t('delete')}
                    title={t('delete')}
                  >
                    {isDeleting ? <Loader2 className="h-5 w-5 animate-spin sm:h-4 sm:w-4" /> : <Trash2 className="h-5 w-5 sm:h-4 sm:w-4" />}
                    <span className="sm:hidden">{t('delete')}</span>
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>
                      {selection.mode === 'all' && selection.excludedIds.size === 0
                        ? tDelete('bulkDelete.confirmTitleAll', { count: totalItems })
                        : tDelete('bulkDelete.confirmTitle', { count: selectedCount })}
                    </AlertDialogTitle>
                    <AlertDialogDescription>
                      {tDelete('bulkDelete.confirmDescription')}
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>{t('cancel')}</AlertDialogCancel>
                    <AlertDialogAction
                      onClick={onDelete}
                      className="bg-destructive text-destructive-foreground hover:bg-destructive/90"
                    >
                      {t('delete')}
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>

              <Button
                variant="ghost"
                size="sm"
                onClick={onClear}
                className="h-14 flex-col gap-1 rounded-xl px-1 text-[10px] font-medium text-muted-foreground sm:h-10 sm:w-10 sm:flex-row sm:gap-0 sm:rounded-md sm:p-0"
                aria-label={t('bulkActions.clearSelection')}
              >
                <X className="h-5 w-5 sm:h-4 sm:w-4" />
                <span className="sm:hidden">{t('bulkActions.clearShort')}</span>
              </Button>
            </>
          ) : (
            <div className="col-span-4 flex items-center justify-between gap-2 text-sm text-muted-foreground sm:col-span-auto">
              <span className="hidden text-xs sm:inline">{t('bulkActions.selectionHint')}</span>
              <Button variant="ghost" size="sm" onClick={onClear} className="h-11 w-full gap-2 rounded-xl border border-border/60 sm:h-9 sm:w-auto sm:border-0">
                <X className="h-4 w-4" />
                <span>{t('cancel')}</span>
              </Button>
            </div>
          )}
        </div>
      </div>

      {/* Pagination */}
      {pagination && totalPages > 1 && (
        <div className="mt-2 flex items-center justify-center gap-1 border-t border-border/60 pt-2 sm:mt-0 sm:justify-end sm:border-0 sm:pt-0">
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8 hidden sm:flex"
            disabled={pagination.page === 1}
            onClick={() => pagination.onPageChange(1)}
            aria-label={t('firstPage')}
          >
            <ChevronsLeft className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            disabled={pagination.page === 1}
            onClick={() => pagination.onPageChange(pagination.page - 1)}
            aria-label={t('previousPage')}
          >
            <ChevronLeft className="h-4 w-4" />
          </Button>
          <span className="px-1 text-sm text-muted-foreground whitespace-nowrap sm:px-2">
            {pagination.page}/{totalPages}
          </span>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            disabled={pagination.page >= totalPages}
            onClick={() => pagination.onPageChange(pagination.page + 1)}
            aria-label={t('nextPage')}
          >
            <ChevronRight className="h-4 w-4" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8 hidden sm:flex"
            disabled={pagination.page >= totalPages}
            onClick={() => pagination.onPageChange(totalPages)}
            aria-label={t('lastPage')}
          >
            <ChevronsRight className="h-4 w-4" />
          </Button>
        </div>
      )}
    </div>
  );
}
