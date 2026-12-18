'use client';

import { useEffect, useRef, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { toast } from 'sonner';
import {
  Camera,
  Loader2,
  RefreshCw,
  Save,
  Shirt,
  Sparkles,
  Trash2,
  Upload,
  UserRound,
} from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { ApiError } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { useItems } from '@/lib/hooks/use-items';
import {
  useCreateTryOn,
  useDeleteTryOnJob,
  useSaveTryOnResult,
  useTryOnHistory,
  useUploadTryonPhoto,
} from '@/lib/hooks/use-tryon';
import type { Item, TryOnJob, UploadedTryOnPhoto } from '@/lib/types';

const CATEGORIES = ['tops', 'bottoms', 'one-pieces'] as const;
type TryOnCategory = (typeof CATEGORIES)[number];

const CATEGORY_BY_TYPE: Record<string, TryOnCategory> = {
  shirt: 'tops',
  't-shirt': 'tops',
  sweater: 'tops',
  hoodie: 'tops',
  jacket: 'tops',
  coat: 'tops',
  blazer: 'tops',
  cardigan: 'tops',
  vest: 'tops',
  blouse: 'tops',
  top: 'tops',
  pants: 'bottoms',
  trousers: 'bottoms',
  jeans: 'bottoms',
  shorts: 'bottoms',
  skirt: 'bottoms',
  dress: 'one-pieces',
  jumpsuit: 'one-pieces',
  romper: 'one-pieces',
};

export default function BeforeBuyPage() {
  const t = useTranslations('dashboard.beforeBuy');
  const tn = useTranslations('nav');
  const describeError = useDescribeError();
  const searchParams = useSearchParams();
  const garmentParam = searchParams.get('garmentId');

  const [personPhoto, setPersonPhoto] = useState<UploadedTryOnPhoto | null>(null);
  const [garmentItem, setGarmentItem] = useState<Item | null>(null);
  const [garmentUpload, setGarmentUpload] = useState<UploadedTryOnPhoto | null>(null);
  const [category, setCategory] = useState<TryOnCategory | ''>('');
  const [consented, setConsented] = useState(false);
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [providerDisabled, setProviderDisabled] = useState(false);

  const personInputRef = useRef<HTMLInputElement>(null);
  const garmentInputRef = useRef<HTMLInputElement>(null);

  const { data: wardrobe } = useItems({ status: 'ready' }, 1, 24);
  const { data: history } = useTryOnHistory();
  const uploadPerson = useUploadTryonPhoto('person-photo');
  const uploadGarment = useUploadTryonPhoto('garment-photo');
  const createTryOn = useCreateTryOn();
  const deleteTryOn = useDeleteTryOnJob();
  const saveTryOn = useSaveTryOnResult();

  const wardrobeItems = wardrobe?.items ?? [];
  const activeJob: TryOnJob | undefined =
    history?.find((j) => j.id === activeJobId) ?? history?.[0];
  const running = activeJob?.status === 'pending' || activeJob?.status === 'processing';

  // Deep link from a garment: ?garmentId=… preselects it once items load.
  useEffect(() => {
    if (!garmentParam || garmentItem) return;
    const found = wardrobeItems.find((i) => i.id === garmentParam);
    if (found) {
      setGarmentItem(found);
      setGarmentUpload(null);
      const mapped = CATEGORY_BY_TYPE[found.type.toLowerCase()];
      if (mapped) setCategory(mapped);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [garmentParam, wardrobeItems, garmentItem]);

  const selectItem = (item: Item) => {
    const mapped = CATEGORY_BY_TYPE[item.type.toLowerCase()];
    if (!mapped) {
      toast.error(t('unsupportedCategory'));
      return;
    }
    setGarmentItem(item);
    setGarmentUpload(null);
    setCategory(mapped);
  };

  const handlePersonFile = async (file: File | undefined) => {
    if (!file) return;
    try {
      const uploaded = await uploadPerson.mutateAsync(file);
      setPersonPhoto(uploaded);
    } catch (error) {
      toast.error(describeError(error, t('uploadFailed')));
    }
  };

  const handleGarmentFile = async (file: File | undefined) => {
    if (!file) return;
    try {
      const uploaded = await uploadGarment.mutateAsync(file);
      setGarmentUpload(uploaded);
      setGarmentItem(null);
    } catch (error) {
      toast.error(describeError(error, t('uploadFailed')));
    }
  };

  const handleTryOn = async () => {
    if (!personPhoto || !consented || (garmentItem ? !category : !garmentUpload || !category)) return;
    try {
      const job = await createTryOn.mutateAsync({
        person_image_path: personPhoto.path,
        garment_item_id: garmentItem?.id,
        garment_image_path: garmentItem ? undefined : garmentUpload?.path,
        category: category || undefined,
        request_key: crypto.randomUUID(),
        consented: true,
      });
      setActiveJobId(job.id);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'VTON_DISABLED') {
        setProviderDisabled(true);
        toast.error(t('providerDisabled'));
        return;
      }
      toast.error(describeError(error, t('tryFailed')));
    }
  };

  const handleSave = async (jobId: string) => {
    try {
      await saveTryOn.mutateAsync(jobId);
      toast.success(t('saved'));
    } catch (error) {
      toast.error(describeError(error, t('tryFailed')));
    }
  };

  const handleDelete = async (jobId: string) => {
    try {
      await deleteTryOn.mutateAsync(jobId);
      if (activeJobId === jobId) setActiveJobId(null);
    } catch (error) {
      toast.error(describeError(error, t('tryFailed')));
    }
  };

  const canTry =
    !!personPhoto && !!category && consented && !!(garmentItem || garmentUpload) && !createTryOn.isPending;

  return (
    <main className="mx-auto w-full max-w-5xl space-y-6 px-4 py-6 pb-28 sm:px-7 lg:pb-16">
      <header className="text-center">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">
          {t('eyebrow')}
        </p>
        <h1 className="mt-2 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
          {tn('beforeBuy')}
        </h1>
        <p className="mx-auto mt-2 max-w-xl text-base font-medium">{t('title')}</p>
        <p className="mx-auto mt-1 max-w-xl text-sm text-muted-foreground">{t('subtitle')}</p>
      </header>

      {providerDisabled && (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-3 text-sm">
          <p className="font-medium">{t('providerDisabled')}</p>
          <p className="mt-0.5 text-muted-foreground">{t('providerDisabledHint')}</p>
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <UserRound className="h-4 w-4 text-primary" />
              {t('personTitle')}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {personPhoto?.url ? (
              <div className="relative overflow-hidden rounded-xl bg-muted">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={personPhoto.url} alt={t('personPhoto')} className="aspect-[3/4] w-full object-cover" />
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="absolute bottom-2 right-2"
                  onClick={() => personInputRef.current?.click()}
                >
                  <Upload className="mr-1.5 h-3.5 w-3.5" />
                  {t('replacePerson')}
                </Button>
              </div>
            ) : (
              <button
                type="button"
                className="flex aspect-[3/4] w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-muted-foreground/30 text-muted-foreground hover:border-muted-foreground/60"
                onClick={() => personInputRef.current?.click()}
              >
                <Upload className="h-6 w-6" />
                <span className="text-sm font-medium">{t('uploadPerson')}</span>
              </button>
            )}
            <input
              ref={personInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              aria-label={t('uploadPerson')}
              onChange={(e) => {
                void handlePersonFile(e.target.files?.[0]);
                e.target.value = '';
              }}
            />
            <p className="text-xs text-muted-foreground">{t('personHint')}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <Shirt className="h-4 w-4 text-primary" />
              {t('garmentTitle')}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {garmentUpload?.url ? (
              <div className="relative overflow-hidden rounded-xl bg-white">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={garmentUpload.url} alt={t('garmentPhoto')} className="aspect-square w-full object-contain" />
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  className="absolute bottom-2 right-2"
                  onClick={() => garmentInputRef.current?.click()}
                >
                  <Upload className="mr-1.5 h-3.5 w-3.5" />
                  {t('replaceGarment')}
                </Button>
              </div>
            ) : garmentItem ? (
              <div className="relative overflow-hidden rounded-xl bg-white">
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img
                  src={garmentItem.medium_url ?? garmentItem.image_url}
                  alt={garmentItem.name ?? garmentItem.type}
                  className="aspect-square w-full object-contain"
                />
                <Badge className="absolute left-2 top-2">{garmentItem.name ?? garmentItem.type}</Badge>
              </div>
            ) : (
              <button
                type="button"
                className="flex aspect-square w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed border-muted-foreground/30 text-muted-foreground hover:border-muted-foreground/60"
                onClick={() => garmentInputRef.current?.click()}
              >
                <Upload className="h-6 w-6" />
                <span className="text-sm font-medium">{t('uploadGarment')}</span>
              </button>
            )}
            <input
              ref={garmentInputRef}
              type="file"
              accept="image/*"
              className="hidden"
              aria-label={t('uploadGarment')}
              onChange={(e) => {
                void handleGarmentFile(e.target.files?.[0]);
                e.target.value = '';
              }}
            />

            {wardrobeItems.length > 0 && (
              <>
                <p className="text-xs font-medium text-muted-foreground">{t('fromWardrobe')}</p>
                <div className="grid max-h-44 grid-cols-4 gap-2 overflow-y-auto pr-1">
                  {wardrobeItems.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      className={`overflow-hidden rounded-lg bg-white ring-offset-2 ${
                        garmentItem?.id === item.id ? 'ring-2 ring-primary' : ''
                      }`}
                      onClick={() => selectItem(item)}
                      aria-label={item.name ?? item.type}
                    >
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img
                        src={item.thumbnail_url ?? item.medium_url}
                        alt={item.name ?? item.type}
                        className="aspect-square w-full object-contain"
                      />
                    </button>
                  ))}
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardContent className="space-y-3 pt-4">
          <div className="flex flex-wrap items-center gap-3">
            <label className="text-sm text-muted-foreground" htmlFor="tryon-category">
              {t('category')}
            </label>
            <Select
              value={category || undefined}
              onValueChange={(v) => setCategory(v as TryOnCategory)}
            >
              <SelectTrigger id="tryon-category" className="w-[180px]">
                <SelectValue placeholder={t('category')} />
              </SelectTrigger>
              <SelectContent>
                {CATEGORIES.map((c) => (
                  <SelectItem key={c} value={c}>
                    {t(`categories.${c === 'one-pieces' ? 'onePieces' : c}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <label className="flex items-start gap-2 text-sm">
            <Checkbox checked={consented} onCheckedChange={(v) => setConsented(v === true)} />
            <span>{t('consentLabel')}</span>
          </label>

          <Button type="button" size="lg" className="w-full sm:w-auto" disabled={!canTry} onClick={handleTryOn}>
            {createTryOn.isPending || running ? (
              <Loader2 className="mr-2 h-4 w-4 animate-spin" />
            ) : (
              <Sparkles className="mr-2 h-4 w-4" />
            )}
            {createTryOn.isPending || running ? t('tryingOn') : t('tryOn')}
          </Button>
          <p className="text-xs text-muted-foreground">{t('aiPreviewNote')}</p>
        </CardContent>
      </Card>

      {activeJob && (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="flex items-center gap-2 text-base">
              <Camera className="h-4 w-4 text-primary" />
              {t('resultTitle')}
              <Badge variant={activeJob.status === 'completed' ? 'default' : 'secondary'}>
                {activeJob.status}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {running && (
              <div className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
                <Loader2 className="h-4 w-4 animate-spin" />
                {t('tryingOn')}
              </div>
            )}
            {activeJob.status === 'failed' && (
              <p className="text-sm text-destructive">{t('failed')}</p>
            )}
            {activeJob.result_image_url && (
              <>
                <div className="grid grid-cols-3 gap-2">
                  {[
                    { url: activeJob.person_image_url, label: t('personPhoto') },
                    { url: activeJob.garment_image_url, label: t('garmentPhoto') },
                    { url: activeJob.result_image_url, label: t('resultPhoto') },
                  ].map((fig) =>
                    fig.url ? (
                      <figure key={fig.label} className="space-y-1">
                        <div className="overflow-hidden rounded-lg bg-muted">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={fig.url} alt={fig.label} className="aspect-[3/4] w-full object-cover" />
                        </div>
                        <figcaption className="text-center text-xs text-muted-foreground">
                          {fig.label}
                        </figcaption>
                      </figure>
                    ) : null,
                  )}
                </div>
                <p className="text-xs text-muted-foreground">{t('aiPreviewNote')}</p>
                <div className="flex flex-wrap gap-2">
                  <Button type="button" size="sm" disabled={saveTryOn.isPending} onClick={() => handleSave(activeJob.id)}>
                    <Save className="mr-1.5 h-3.5 w-3.5" />
                    {t('saveResult')}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    disabled={createTryOn.isPending}
                    onClick={handleTryOn}
                  >
                    <RefreshCw className="mr-1.5 h-3.5 w-3.5" />
                    {t('retry')}
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={deleteTryOn.isPending}
                    onClick={() => void handleDelete(activeJob.id)}
                  >
                    <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                    {t('deleteResult')}
                  </Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-base">{t('historyTitle')}</CardTitle>
        </CardHeader>
        <CardContent>
          {history && history.length > 0 ? (
            <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
              {history.map((job) => (
                <button
                  key={job.id}
                  type="button"
                  className={`relative overflow-hidden rounded-lg bg-muted ${
                    activeJob?.id === job.id ? 'ring-2 ring-primary' : ''
                  }`}
                  onClick={() => setActiveJobId(job.id)}
                  aria-label={job.status}
                >
                  {job.result_image_url || job.person_image_url ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img
                      src={job.result_image_url ?? job.person_image_url ?? undefined}
                      alt={t('resultPhoto')}
                      className="aspect-square w-full object-cover"
                    />
                  ) : (
                    <span className="flex aspect-square items-center justify-center text-xs text-muted-foreground">
                      {job.status}
                    </span>
                  )}
                </button>
              ))}
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">{t('noHistory')}</p>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
