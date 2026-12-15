'use client';

import { useEffect, useRef, useState } from 'react';
import { Loader2, ScanLine, Upload } from 'lucide-react';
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
export function ScanOutfitDialog({ open, onOpenChange }: ScanOutfitDialogProps) {
  const t = useTranslations('wardrobe.scanOutfit');
  const tc = useTranslations('common');
  const describeError = useDescribeError();
  const createItem = useCreateItem();
  const deleteItem = useDeleteItem();

  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [uploaded, setUploaded] = useState<Uploaded | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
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
        <DialogHeader className="shrink-0 px-4 pb-3 pt-5 text-left sm:px-6 sm:pt-6">
          <DialogTitle>{t('title')}</DialogTitle>
          <DialogDescription>{t('description')}</DialogDescription>
        </DialogHeader>

        <div className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 pb-3 sm:px-6">
          <label
            className="flex min-h-40 cursor-pointer flex-col items-center justify-center gap-2 overflow-hidden rounded-lg border-2 border-dashed border-border bg-muted/50 p-3 text-center text-sm text-muted-foreground transition-colors hover:border-primary hover:bg-secondary sm:min-h-48 sm:p-4"
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              handleFile(e.dataTransfer.files?.[0]);
            }}
          >
            {previewUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img
                src={previewUrl}
                alt={t('previewAlt')}
                className="max-h-52 w-auto rounded-md object-contain sm:max-h-72"
              />
            ) : (
              <>
                <Upload className="h-8 w-8" />
                <span>{t('choosePhoto')}</span>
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

          <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
            <li>{t('tips.fullBody')}</li>
            <li>{t('tips.light')}</li>
            <li>{t('tips.review')}</li>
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
