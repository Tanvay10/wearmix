'use client';

import { useEffect, useRef, useState } from 'react';
import { Check, Loader2, ScanLine, Upload } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import { SplitPhotoDialog } from '@/components/split-photo-dialog';
import { AdProcessingController } from '@/components/ads/AdProcessingController';
import { Button } from '@/components/ui/button';
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from '@/components/ui/dialog';
import { ApiError } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { useCreateItem, useDeleteItem } from '@/lib/hooks/use-items';
import { ACCEPTED_IMAGE_INPUT } from '@/lib/image-types';
import type { Item } from '@/lib/types';

interface ScanOutfitDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Photo dropped on the scan page, handed off instead of picking it again here. */
  initialFile?: File | null;
  onInitialFileConsumed?: () => void;
}

interface Uploaded {
  id: string;
  imageUrl: string;
}

/**
 * Outfit scanner: pick a full-body photo, let the AI find each garment, adjust the boxes,
 * and turn every box into its own wardrobe item.
 *
 * It reuses the split-photo flow. The photo is uploaded as a temporary item (without AI
 * tagging, since the whole-outfit photo is not a garment). On success the split archives it,
 * keeping the original out of the wardrobe grid. If the user backs out, the temporary item is
 * deleted so no stray full-body photo is left behind.
 */
export function ScanOutfitDialog({ open, onOpenChange, initialFile, onInitialFileConsumed }: ScanOutfitDialogProps) {
  const t = useTranslations('wardrobe.scanOutfit');
  const tc = useTranslations('common');
  const describeError = useDescribeError();
  const createItem = useCreateItem();
  const deleteItem = useDeleteItem();

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploaded, setUploaded] = useState<Uploaded | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const finished = useRef(false);

  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const reset = () => {
    setFile(null);
    setUploaded(null);
    setUploadError(null);
    setDragging(false);
    finished.current = false;
  };

  const handleClose = () => {
    reset();
    onOpenChange(false);
  };

  const handleFile = (picked: File | undefined) => {
    if (!picked) return;
    if (!picked.type.startsWith('image/')) {
      toast.error(t('notAnImage'));
      return;
    }
    setUploadError(null);
    setFile(picked);
  };

  const handleScan = async () => {
    if (!file) return;
    const formData = new FormData();
    formData.append('image', file);
    // The AI looks for garments in the next step; tagging the whole outfit photo would only
    // produce a meaningless "item" and spend a model call.
    formData.append('skip_ai', 'true');
    try {
      const item = (await createItem.mutateAsync(formData)) as Item;
      const imageUrl = item.medium_url ?? item.image_url;
      if (!imageUrl) {
        setUploadError(t('uploadFailed'));
        deleteItem.mutate(item.id);
        return;
      }
      finished.current = false;
      setUploaded({ id: item.id, imageUrl });
    } catch (error) {
      if (error instanceof ApiError && error.status === 401) return;
      setUploadError(describeError(error, t('uploadFailed')));
    }
  };

  const handleSplitClosed = () => {
    // After a successful split the original is archived by the server; otherwise the user backed
    // out and the temporary upload is removed.
    if (uploaded && !finished.current) {
      deleteItem.mutate(uploaded.id);
    }
    handleClose();
  };

  // A photo dropped on the scan page arrives here pre-selected.
  useEffect(() => {
    if (open && initialFile) {
      handleFile(initialFile);
      onInitialFileConsumed?.();
    }
    // Runs only when the dialog opens with a handed-off file.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open, initialFile]);

  if (uploaded) {
    return (
      <SplitPhotoDialog
        itemId={uploaded.id}
        imageUrl={uploaded.imageUrl}
        open={open}
        onClose={handleSplitClosed}
        onDone={() => {
          finished.current = true;
        }}
      />
    );
  }

  return (
    <Dialog open={open} onOpenChange={(isOpen) => !isOpen && handleClose()}>
      <DialogContent className="z-[60] flex w-[calc(100vw-1.5rem)] max-w-lg max-h-[calc(100vh-7rem)] max-h-[calc(100dvh-7rem)] flex-col gap-0 overflow-hidden p-0 sm:max-h-[90vh]">
        <AdProcessingController placement="garmentDetection" active={createItem.isPending} />
        <DialogHeader className="flex shrink-0 flex-row items-start gap-3 px-4 pb-3 pt-5 text-left sm:px-6 sm:pt-6">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground">
            <ScanLine className="h-5 w-5" aria-hidden="true" />
          </span>
          <span className="min-w-0">
            <DialogTitle>{t('title')}</DialogTitle>
            <DialogDescription className="mt-1">{t('description')}</DialogDescription>
          </span>
        </DialogHeader>

        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 pb-3 sm:px-6">
          <label
            className={`relative flex min-h-48 cursor-pointer flex-col items-center justify-center gap-3 overflow-hidden rounded-2xl border-2 border-dashed p-4 text-center text-sm transition-all duration-300 sm:min-h-56 sm:p-6 ${
              dragging
                ? 'border-primary bg-accent/60 shadow-inner'
                : 'border-border bg-muted/40 text-muted-foreground hover:border-primary/60 hover:bg-accent/40'
            }`}
            onDragEnter={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragOver={(e) => e.preventDefault()}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              handleFile(e.dataTransfer.files?.[0]);
            }}
          >
            {previewUrl ? (
              <>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={previewUrl}
                  alt={t('previewAlt')}
                  className="max-h-52 w-auto rounded-xl object-contain shadow-sm sm:max-h-72"
                />
                <span className="absolute bottom-3 left-1/2 max-w-[90%] -translate-x-1/2 rounded-full bg-black/60 px-3 py-1 text-center text-xs font-medium text-white backdrop-blur">
                  {t('choosePhoto')}
                </span>
              </>
            ) : (
              <>
                <span
                  className={`grid h-16 w-16 place-items-center rounded-full bg-accent text-accent-foreground transition-transform duration-300 ${dragging ? 'scale-110' : ''}`}
                >
                  <Upload className="h-7 w-7" aria-hidden="true" />
                </span>
                <span className="font-medium text-foreground">{t('choosePhoto')}</span>
                <span className="max-w-xs text-xs leading-relaxed">{t('tips.light')}</span>
              </>
            )}
            <input
              type="file"
              accept={ACCEPTED_IMAGE_INPUT}
              className="sr-only"
              data-testid="scan-outfit-input"
              onChange={(e) => {
                handleFile(e.target.files?.[0]);
                e.target.value = '';
              }}
            />
          </label>

          {uploadError && (
            <div
              role="alert"
              className="flex flex-wrap items-center justify-between gap-2 text-sm text-destructive"
            >
              <span>{uploadError}</span>
              <Button
                variant="outline"
                size="sm"
                onClick={handleScan}
                disabled={!file || createItem.isPending}
              >
                {tc('retry')}
              </Button>
            </div>
          )}

          <ul className="space-y-2 text-xs leading-relaxed text-muted-foreground">
            {[t('tips.fullBody'), t('tips.light'), t('tips.review')].map((tip) => (
              <li key={tip} className="flex items-start gap-2">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
                {tip}
              </li>
            ))}
          </ul>
        </div>

        <div className="flex shrink-0 justify-end gap-2 border-t bg-background px-4 py-3 sm:px-6">
          <Button variant="ghost" onClick={handleClose} disabled={createItem.isPending}>
            {tc('cancel')}
          </Button>
          <Button onClick={handleScan} disabled={!file || createItem.isPending}>
            {createItem.isPending ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <ScanLine className="mr-2 h-5 w-5" strokeWidth={2.5} />
            )}
            {createItem.isPending ? t('uploading') : t('scan')}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
