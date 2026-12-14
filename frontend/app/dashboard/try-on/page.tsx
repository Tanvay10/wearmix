'use client';

import { AdProcessingController } from '@/components/ads/AdProcessingController';
import { useMemo, useState } from 'react';
import Image from 'next/image';
import { useSession } from 'next-auth/react';
import { Check, ImagePlus, Loader2, ShieldCheck, Sparkles, Trash2, Upload } from 'lucide-react';
import { toast } from 'sonner';
import { useTranslations } from 'next-intl';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from '@/lib/api';
import { useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import { useItems } from '@/lib/hooks/use-items';
import { useVirtualTryOnEnabled } from '@/lib/hooks/use-features';
import { useDescribeError } from '@/lib/errors';
import type { Item } from '@/lib/types';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';

interface TryOnJob {
  id: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  person_image_url: string | null;
  result_image_url: string | null;
  garment_item_ids: string[];
  error_code: string | null;
  provider_usage: Record<string, number> | null;
  created_at: string;
}

const TRYON_QUERY_KEY = ['virtual-tryon', 'jobs'];
const MAX_GARMENTS = 4;

function garmentName(item: Item) {
  return [item.primary_color, item.subtype || item.type].filter(Boolean).join(' ') || 'Garment';
}

export default function VirtualTryOnPage() {
  const t = useTranslations('tryOn');
  const tc = useTranslations('common');
  const describeError = useDescribeError();
  const { status } = useSession();
  useSetTokenIfAvailable();
  const queryClient = useQueryClient();
  const enabled = useVirtualTryOnEnabled();
  const itemsQuery = useItems({ is_archived: false }, 1, 100);
  const [personPhoto, setPersonPhoto] = useState<File | null>(null);
  const [garmentPhoto, setGarmentPhoto] = useState<File | null>(null);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [consent, setConsent] = useState(false);

  const jobsQuery = useQuery({
    queryKey: TRYON_QUERY_KEY,
    queryFn: () => api.get<TryOnJob[]>('/virtual-tryon'),
    enabled: status !== 'loading' && enabled !== false,
    refetchInterval: (query) =>
      query.state.data?.some((job) => job.status === 'pending' || job.status === 'processing')
        ? 2000
        : false,
  });

  const availableItems = useMemo(
    () => (itemsQuery.data?.items ?? []).filter((item) => item.status === 'ready' && !item.is_archived),
    [itemsQuery.data?.items],
  );

  const createJob = useMutation({
    mutationFn: async () => {
      if (!personPhoto || !consent) throw new Error('Choose a photo and accept the privacy consent.');
      const form = new FormData();
      form.append('person_photo', personPhoto);
      form.append('garment_item_ids', JSON.stringify(selectedIds));
      form.append('consent', 'true');
      form.append('request_key', crypto.randomUUID());
      if (garmentPhoto) form.append('garment_photo', garmentPhoto);
      return api.postForm<TryOnJob>('/virtual-tryon', form);
    },
    onSuccess: async (job) => {
      toast.success(job.status === 'failed' ? t('failure') : t('generating'));
      await queryClient.invalidateQueries({ queryKey: TRYON_QUERY_KEY });
    },
    onError: (error) => toast.error(describeError(error, t('failure'))),
  });

  const deleteJob = useMutation({
    mutationFn: (id: string) => api.delete<void>(`/virtual-tryon/${id}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TRYON_QUERY_KEY }),
    onError: (error) => toast.error(describeError(error, t('failure'))),
  });

  const regenerateJob = useMutation({
    mutationFn: (id: string) => api.post<TryOnJob>(`/virtual-tryon/${id}/regenerate`),
    onSuccess: async () => {
      toast.success(t('generating'));
      await queryClient.invalidateQueries({ queryKey: TRYON_QUERY_KEY });
    },
    onError: (error) => toast.error(describeError(error, t('failure'))),
  });

  const toggleItem = (id: string) => {
    setSelectedIds((current) => {
      if (current.includes(id)) return current.filter((value) => value !== id);
      if (current.length + Number(!!garmentPhoto) >= MAX_GARMENTS) {
        toast.error(t('selectOneToFour'));
        return current;
      }
      return [...current, id];
    });
  };

  const canGenerate = Boolean(
    personPhoto && consent && (selectedIds.length > 0 || garmentPhoto) &&
    selectedIds.length + Number(!!garmentPhoto) <= MAX_GARMENTS && !createJob.isPending,
  );

  if (enabled === false) {
    return (
      <div className="mx-auto max-w-3xl space-y-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-[.18em] text-primary">WEARMIX STUDIO</p>
          <h1 className="page-title mt-2">{t('title')}</h1>
          <p className="mt-2 max-w-xl text-muted-foreground">{t('subtitle')}</p>
        </div>
        <Card className="rounded-3xl border-border/60">
          <CardContent className="p-6 text-sm text-muted-foreground">{t('providerDisabled')}</CardContent>
        </Card>
      </div>
    );
  }

  const jobs = jobsQuery.data ?? [];

  const hasProcessingJob =
    createJob.isPending ||
    jobs.some((job) => job.status === 'pending' || job.status === 'processing');

  return (
    <div className="mx-auto max-w-6xl space-y-7 pb-4">
      <AdProcessingController placement="virtualTryOn" active={hasProcessingJob} />
      <header className="max-w-2xl space-y-2">
        <p className="text-xs font-medium uppercase tracking-[.18em] text-primary">WEARMIX STUDIO</p>
        <h1 className="page-title">{t('title')}</h1>
        <p className="text-muted-foreground">{t('subtitle')}</p>
      </header>

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.15fr)_minmax(320px,.85fr)]">
        <Card className="overflow-hidden rounded-3xl border-border/60 shadow-sm">
          <CardHeader className="pb-3">
            <CardTitle className="font-serif text-2xl">{t('stepPhoto')}</CardTitle>
            <CardDescription>{t('personHint')}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            <label className="flex min-h-56 cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed border-border bg-muted/30 p-6 text-center transition-colors hover:bg-muted/60">
              <input
                className="sr-only"
                type="file"
                accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
                onChange={(event) => setPersonPhoto(event.target.files?.[0] ?? null)}
              />
              {personPhoto ? (
                <>
                  <ImagePlus className="mb-3 h-7 w-7 text-primary" />
                  <span className="max-w-full truncate text-sm font-medium">{personPhoto.name}</span>
                  <span className="mt-1 text-xs text-muted-foreground">{t('uploadPerson')}</span>
                </>
              ) : (
                <>
                  <Upload className="mb-3 h-7 w-7 text-muted-foreground" />
                  <span className="text-sm font-medium">{t('uploadPerson')}</span>
                  <span className="mt-1 text-xs text-muted-foreground">{t('personHint')}</span>
                </>
              )}
            </label>

            <div className="space-y-3 border-t border-border/60 pt-5">
              <div className="flex items-end justify-between gap-3">
                <div>
                  <h2 className="font-serif text-xl">{t('stepGarments')}</h2>
                  <p className="mt-1 text-sm text-muted-foreground">{t('chooseCloset')}</p>
                </div>
                <Badge variant="secondary">{selectedIds.length + Number(!!garmentPhoto)} / {MAX_GARMENTS}</Badge>
              </div>
              {itemsQuery.isLoading ? (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {Array.from({ length: 6 }).map((_, index) => <div key={index} className="aspect-[4/5] animate-pulse rounded-2xl bg-muted" />)}
                </div>
              ) : availableItems.length === 0 ? (
                <p className="rounded-2xl bg-muted/40 p-4 text-sm text-muted-foreground">{t('empty')}</p>
              ) : (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                  {availableItems.map((item) => {
                    const isSelected = selectedIds.includes(item.id);
                    return (
                      <button
                        key={item.id}
                        type="button"
                        aria-pressed={isSelected}
                        onClick={() => toggleItem(item.id)}
                        className={`group overflow-hidden rounded-2xl text-left transition-all ${isSelected ? 'ring-2 ring-primary ring-offset-2 ring-offset-background' : 'hover:-translate-y-0.5'}`}
                      >
                        <div className="relative aspect-[4/5] bg-muted">
                          {item.thumbnail_url || item.image_url ? (
                            <Image src={(item.thumbnail_url || item.image_url)!} alt={garmentName(item)} fill sizes="(max-width: 640px) 45vw, 210px" className="object-cover" />
                          ) : <div className="flex h-full items-center justify-center text-muted-foreground">{garmentName(item)}</div>}
                          {isSelected && <span className="absolute right-2 top-2 grid h-7 w-7 place-items-center rounded-full bg-primary text-primary-foreground"><Check className="h-4 w-4" /></span>}
                        </div>
                        <span className="block truncate px-1 pt-2 text-sm font-medium">{garmentName(item)}</span>
                      </button>
                    );
                  })}
                </div>
              )}
              <label className="flex cursor-pointer items-center gap-3 rounded-2xl border border-border/60 p-4 text-sm transition-colors hover:bg-muted/40">
                <ImagePlus className="h-5 w-5 shrink-0 text-muted-foreground" />
                <span className="min-w-0 flex-1 truncate">{garmentPhoto?.name || t('uploadProduct')}</span>
                <input
                  className="sr-only"
                  type="file"
                  accept="image/jpeg,image/png,image/webp,image/heic,image/heif"
                  onChange={(event) => setGarmentPhoto(event.target.files?.[0] ?? null)}
                />
              </label>
              {garmentPhoto && <Button type="button" size="sm" variant="ghost" onClick={() => setGarmentPhoto(null)}>{tc('remove')}</Button>}
            </div>

            <div className="flex items-start gap-3 rounded-2xl bg-muted/40 p-4">
              <Checkbox id="tryon-consent" checked={consent} onCheckedChange={(checked) => setConsent(checked === true)} className="mt-0.5" />
              <label htmlFor="tryon-consent" className="cursor-pointer text-sm leading-6">{t('consent')}</label>
            </div>
            <p className="flex items-start gap-2 text-xs leading-5 text-muted-foreground"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />{t('consentText')}</p>
            <Button className="h-12 w-full rounded-full" disabled={!canGenerate || enabled === undefined} onClick={() => createJob.mutate()}>
              {createJob.isPending ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Sparkles className="mr-2 h-4 w-4" />}
              {createJob.isPending ? t('generating') : t('generate')}
            </Button>
            <p className="text-center text-xs text-muted-foreground">{t('costNote')}</p>
          </CardContent>
        </Card>

        <section className="space-y-4">
          <div className="flex items-center justify-between gap-3">
            <h2 className="font-serif text-2xl">{t('history')}</h2>
            <Sparkles className="h-5 w-5 text-primary" />
          </div>
          {jobsQuery.isError && <p className="rounded-2xl bg-destructive/5 p-4 text-sm text-destructive">{describeError(jobsQuery.error, t('failure'))}</p>}
          {jobsQuery.isLoading ? (
            <div className="aspect-[4/5] animate-pulse rounded-3xl bg-muted" />
          ) : jobs.length === 0 ? (
            <div className="flex min-h-56 flex-col items-center justify-center rounded-3xl border border-dashed border-border/70 bg-card/50 p-6 text-center text-sm text-muted-foreground">
              <Sparkles className="mb-3 h-7 w-7" />{t('empty')}
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-1">
              {jobs.map((job) => (
                <Card key={job.id} className="overflow-hidden rounded-3xl border-border/60">
                  <div className="grid grid-cols-2 gap-px bg-border/60">
                    <div className="relative aspect-[4/5] bg-muted">
                      {job.person_image_url && <Image src={job.person_image_url} alt={t('before')} fill sizes="(max-width: 640px) 45vw, 320px" className="object-cover" />}
                      <Badge className="absolute left-2 top-2" variant="secondary">{t('before')}</Badge>
                    </div>
                    <div className="relative aspect-[4/5] bg-muted">
                      {job.result_image_url ? <Image src={job.result_image_url} alt={t('after')} fill sizes="(max-width: 640px) 45vw, 320px" className="object-cover" /> : <div className="flex h-full flex-col items-center justify-center gap-2 p-3 text-center text-xs text-muted-foreground"><Loader2 className="h-5 w-5 animate-spin" />{t(job.status)}</div>}
                      <Badge className="absolute left-2 top-2" variant="secondary">{t('after')}</Badge>
                    </div>
                  </div>
                  <CardContent className="space-y-3 p-4">
                    <p className="text-xs leading-5 text-muted-foreground">{t('previewNotice')}</p>
                    {job.error_code && <p className="text-xs text-destructive">{
                      job.error_code === 'AI_DAILY_LIMIT_REACHED'
                        ? t('dailyLimit')
                        : job.error_code === 'AI_BUDGET_UNAVAILABLE'
                          ? t('budgetUnavailable')
                          : t('failure')
                    }</p>}
                    <div className="flex items-center justify-between gap-3">
                      <Badge variant={job.status === 'completed' ? 'secondary' : 'outline'}>{t(job.status)}</Badge>
                      <div className="flex items-center gap-1">
                        {(job.status === 'completed' || job.status === 'failed') && <Button type="button" size="sm" variant="ghost" disabled={regenerateJob.isPending} onClick={() => regenerateJob.mutate(job.id)}>{t('tryAnother')}</Button>}
                        <Button type="button" size="sm" variant="ghost" disabled={job.status === 'processing' || job.status === 'pending' || deleteJob.isPending} onClick={() => deleteJob.mutate(job.id)} aria-label={t('delete')}>
                          <Trash2 className="mr-1.5 h-4 w-4" />{t('delete')}
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
