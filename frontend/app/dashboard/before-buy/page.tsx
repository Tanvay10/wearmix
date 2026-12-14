'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { ArrowRight, Loader2, ShoppingBag, Sparkles, Upload } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { api } from '@/lib/api';
import { useSetTokenIfAvailable } from '@/lib/hooks/use-session-token';
import { useTranslations } from 'next-intl';

type Match = {
  item_id: string;
  title: string;
  score: number;
  visual_similarity: number | null;
  reasons: string[];
};

type Compatibility = {
  category: string;
  color: string;
  matches: Match[];
  preview_type: 'wardrobe_compatibility';
  message: string;
};

const categories = ['shirt', 't-shirt', 'top', 'pants', 'jeans', 'shorts', 'dress', 'jumpsuit', 'skirt', 'jacket', 'coat', 'sweater', 'blazer', 'shoes', 'bag'];

export default function BeforeBuyPage() {
  useSetTokenIfAvailable();
  const t = useTranslations('nav');
  const [photo, setPhoto] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [category, setCategory] = useState('');
  const [color, setColor] = useState('');
  const [style, setStyle] = useState('');
  const [occasion, setOccasion] = useState('casual');
  const [result, setResult] = useState<Compatibility | null>(null);
  const [errorMessage, setErrorMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!photo) {
      setPreview(null);
      return;
    }
    const url = URL.createObjectURL(photo);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [photo]);

  const analyze = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!photo) return;
    setErrorMessage('');
    setResult(null);
    setIsLoading(true);
    const data = new FormData();
    data.append('product_photo', photo);
    data.append('occasion', occasion);
    if (category) data.append('category', category);
    if (color) data.append('color', color);
    if (style) data.append('style', style);
    try {
      setResult(await api.postForm<Compatibility>('/purchase-compatibility/check', data));
    } catch {
      setErrorMessage('We could not compare this photo. Add a garment category or try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <main className="mx-auto w-full max-w-6xl space-y-8 px-4 py-7 pb-28 sm:px-7 sm:py-10 lg:pb-10">
      <header className="max-w-2xl">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-muted-foreground">Wardrobe compatibility</p>
        <h1 className="mt-2 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">{t('beforeBuy')}</h1>
        <p className="mt-3 max-w-xl text-sm leading-6 text-muted-foreground">See how a potential purchase could work with the pieces you already own.</p>
      </header>

      <div className="grid gap-7 lg:grid-cols-[minmax(280px,0.85fr)_minmax(0,1.15fr)]">
        <Card className="overflow-hidden">
          <CardContent className="p-5 sm:p-6">
            <form onSubmit={analyze} className="space-y-5">
              <label className="group relative flex min-h-64 cursor-pointer flex-col items-center justify-center overflow-hidden rounded-2xl border border-dashed border-border bg-muted/35 text-center transition-colors hover:bg-muted/60">
                {preview ? (
                  <img src={preview} alt="Product photo preview" className="absolute inset-0 h-full w-full object-contain p-3" />
                ) : (
                  <span className="flex flex-col items-center px-6 py-10">
                    <span className="mb-3 grid h-12 w-12 place-items-center rounded-full bg-background shadow-sm"><Upload className="h-5 w-5" /></span>
                    <span className="font-medium">Add a product photo</span>
                    <span className="mt-1 text-xs text-muted-foreground">JPG, PNG or WebP · up to 10 MB</span>
                  </span>
                )}
                <input className="sr-only" type="file" accept="image/jpeg,image/png,image/webp,image/heic,image/heif" onChange={(event) => setPhoto(event.target.files?.[0] ?? null)} />
                {preview && <span className="absolute bottom-3 rounded-full bg-background/90 px-3 py-1.5 text-xs shadow-sm">Change photo</span>}
              </label>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="space-y-1.5 text-sm"><span className="font-medium">Garment category</span>
                  <select value={category} onChange={(event) => setCategory(event.target.value)} className="h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                    <option value="">Auto-detect from photo</option>{categories.map((item) => <option key={item} value={item}>{item.replace('-', ' ')}</option>)}
                  </select>
                </label>
                <label className="space-y-1.5 text-sm"><span className="font-medium">Occasion</span>
                  <select value={occasion} onChange={(event) => setOccasion(event.target.value)} className="h-10 w-full rounded-lg border border-input bg-background px-3 text-sm">
                    {['casual', 'office', 'formal', 'date', 'travel', 'party'].map((item) => <option key={item} value={item}>{item}</option>)}
                  </select>
                </label>
                <label className="space-y-1.5 text-sm"><span className="font-medium">Color <span className="font-normal text-muted-foreground">(optional)</span></span><Input value={color} onChange={(event) => setColor(event.target.value)} placeholder="Detected locally if blank" /></label>
                <label className="space-y-1.5 text-sm"><span className="font-medium">Style <span className="font-normal text-muted-foreground">(optional)</span></span><Input value={style} onChange={(event) => setStyle(event.target.value)} placeholder="e.g. classic, relaxed" /></label>
              </div>
              <p className="text-xs leading-5 text-muted-foreground">Choose a category to avoid hosted image analysis. Color is estimated locally. Your product photo is not added to your closet.</p>
              {errorMessage && <p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
              <Button type="submit" disabled={!photo || isLoading} className="w-full gap-2 rounded-xl">
                {isLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />} {isLoading ? 'Comparing…' : 'Compare with my closet'} {!isLoading && <ArrowRight className="h-4 w-4" />}
              </Button>
            </form>
          </CardContent>
        </Card>

        <section className="space-y-4" aria-live="polite">
          {isLoading ? (
            <Card className="flex min-h-80 items-center justify-center"><CardContent className="flex flex-col items-center gap-3 py-12 text-center"><Loader2 className="h-7 w-7 animate-spin text-primary"/><p className="text-sm text-muted-foreground">Comparing it with your saved pieces…</p></CardContent></Card>
          ) : result ? (
            <>
              <div className="flex items-end justify-between gap-3"><div><p className="text-xs font-medium uppercase tracking-[0.18em] text-muted-foreground">Your wardrobe</p><h2 className="mt-1 font-serif text-2xl font-semibold">Pieces that work with it</h2></div><Badge variant="secondary" className="capitalize">{result.color || result.category}</Badge></div>
              <p className="text-sm text-muted-foreground">{result.message}</p>
              {result.matches.length ? <div className="grid gap-3 sm:grid-cols-2">{result.matches.map((match) => <Card key={match.item_id} className="group transition-transform hover:-translate-y-0.5"><CardContent className="flex h-full flex-col p-4"><div className="flex items-start justify-between gap-3"><div className="flex min-w-0 items-center gap-3"><span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-muted"><ShoppingBag className="h-4 w-4 text-muted-foreground" /></span><h3 className="truncate text-sm font-medium capitalize">{match.title}</h3></div><span className="shrink-0 text-lg font-semibold tabular-nums">{match.score}<span className="text-xs text-muted-foreground">%</span></span></div><div className="mt-4 flex flex-wrap gap-1.5">{match.reasons.map((reason) => <Badge key={reason} variant="outline" className="whitespace-normal text-[10px] font-normal">{reason}</Badge>)}</div></CardContent></Card>)}</div> : <Card><CardContent className="py-12 text-center text-sm text-muted-foreground">Add a few more garments to find a good match.</CardContent></Card>}
              <p className="rounded-xl bg-muted/50 px-4 py-3 text-xs leading-5 text-muted-foreground">Compatibility preview only. This score does not predict size, fit, fabric behavior, or show a virtual try-on.</p>
            </>
          ) : (
            <Card className="flex min-h-80 items-center justify-center border-dashed bg-transparent shadow-none"><CardContent className="max-w-sm py-12 text-center"><span className="mx-auto mb-4 grid h-12 w-12 place-items-center rounded-full bg-muted"><ShoppingBag className="h-5 w-5" /></span><h2 className="font-serif text-xl font-semibold">A more thoughtful shopping list</h2><p className="mt-2 text-sm leading-6 text-muted-foreground">Upload one product photo to compare its color, category and style with your own wardrobe.</p></CardContent></Card>
          )}
        </section>
      </div>
    </main>
  );
}
