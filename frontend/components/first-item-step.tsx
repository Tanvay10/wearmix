'use client';

import { useEffect, useState } from 'react';
import { Camera, ImagePlus, Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';

import { Button, buttonVariants } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ACCEPTED_IMAGE_INPUT } from '@/lib/image-types';
import { useCreateItem } from '@/lib/hooks/use-items';
import { useClothingTypes } from '@/lib/hooks/use-translated-constants';

export function FirstItemStep({ onNext, onSkip }: { onNext: () => void; onSkip: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [itemType, setItemType] = useState('');
  const createItem = useCreateItem();
  const t = useTranslations('onboarding');
  const clothingTypes = useClothingTypes();

  // Clean up blob URL on unmount or when preview changes on unmount or when preview changes
  useEffect(() => {
    return () => {
      if (preview) {
        URL.revokeObjectURL(preview);
      }
    };
  }, [preview]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0];
    if (selected) {
      // Revoke previous preview URL if exists
      if (preview) {
        URL.revokeObjectURL(preview);
      }
      setFile(selected);
      setPreview(URL.createObjectURL(selected));
    }
  };

  const clearFile = () => {
    if (preview) {
      URL.revokeObjectURL(preview);
    }
    setFile(null);
    setPreview(null);
  };

  const handleUpload = async () => {
    if (!file || !itemType) return;

    const formData = new FormData();
    formData.append('image', file);
    formData.append('type', itemType);

    try {
      await createItem.mutateAsync(formData);
      toast.success(t('firstItem.uploadSuccess'));
      onNext();
    } catch (error) {
      toast.error(t('firstItem.uploadError'));
    }
  };

  return (
    <div className="space-y-6 max-w-md mx-auto">
      <div className="text-center">
        <h2 className="text-2xl font-bold tracking-tight">{t('firstItem.title')}</h2>
        <p className="text-muted-foreground mt-1">
          {t('firstItem.description')}
        </p>
      </div>

      <Card>
        <CardContent className="pt-6 space-y-4">
          {preview ? (
            <div className="space-y-4">
              <div className="relative aspect-square rounded-lg overflow-hidden bg-muted">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={preview}
                  alt={t('firstItem.previewAlt')}
                  className="w-full h-full object-contain"
                />
              </div>
              <Button
                variant="outline"
                className="w-full"
                onClick={clearFile}
              >
                {t('firstItem.chooseDifferentPhoto')}
              </Button>
            </div>
          ) : (
            <div className="flex w-full flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 aspect-square">
              <div className="flex flex-col items-center justify-center pt-5 pb-6">
                <Camera className="w-12 h-12 text-muted-foreground mb-4" />
                <p className="mb-2 text-sm font-medium">{t('firstItem.uploadPrompt')}</p>
                <p className="text-xs text-muted-foreground">{t('firstItem.formatHint')}</p>
              </div>
              <div className="flex w-full max-w-xs flex-col gap-2 pb-6 sm:flex-row">
                <label
                  htmlFor="first-item-camera"
                  className={`${buttonVariants({ variant: 'outline' })} flex-1 cursor-pointer gap-2`}
                >
                  <Camera className="h-4 w-4" />
                  {t('firstItem.takePhoto')}
                </label>
                <input
                  id="first-item-camera"
                  type="file"
                  className="hidden"
                  accept={ACCEPTED_IMAGE_INPUT}
                  capture="environment"
                  onChange={handleFileChange}
                />
                <label
                  htmlFor="first-item-gallery"
                  className={`${buttonVariants({ variant: 'outline' })} flex-1 cursor-pointer gap-2`}
                >
                  <ImagePlus className="h-4 w-4" />
                  {t('firstItem.chooseFromGallery')}
                </label>
                <input
                  id="first-item-gallery"
                  type="file"
                  className="hidden"
                  accept={ACCEPTED_IMAGE_INPUT}
                  onChange={handleFileChange}
                />
              </div>
            </div>
          )}

          {file && (
            <div className="space-y-2">
              <Label htmlFor="item-type">{t('firstItem.typeLabel')}</Label>
              <Select value={itemType} onValueChange={setItemType}>
                <SelectTrigger>
                  <SelectValue placeholder={t('firstItem.typePlaceholder')} />
                </SelectTrigger>
                <SelectContent>
                  {clothingTypes.map((type) => (
                    <SelectItem key={type.value} value={type.value}>
                      {type.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          )}

          <Button
            className="w-full"
            onClick={handleUpload}
            disabled={!file || !itemType || createItem.isPending}
          >
            {createItem.isPending && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            {t('firstItem.addToWardrobe')}
          </Button>
        </CardContent>
      </Card>

      <div className="text-center">
        <Button variant="ghost" onClick={onSkip}>
          {t('skipForNow')}
        </Button>
      </div>
    </div>
  );
}

