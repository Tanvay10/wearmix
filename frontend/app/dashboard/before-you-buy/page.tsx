'use client';

import { useEffect, useState } from 'react';
import Image from 'next/image';
import { useTranslations } from 'next-intl';
import { BellRing, Camera, Check, Heart, ImagePlus, Loader2, Sparkles } from 'lucide-react';
import { toast } from 'sonner';

import { Button } from '@/components/ui/button';
import { Card, CardContent } from '@/components/ui/card';
import { api } from '@/lib/api';
import { useDescribeError } from '@/lib/errors';
import { cn } from '@/lib/utils';

const FEATURE_KEY = 'before_you_buy';

const STEPS = [
  { icon: ImagePlus, titleKey: 'step1Title', descKey: 'step1Desc' },
  { icon: Camera, titleKey: 'step2Title', descKey: 'step2Desc' },
  { icon: Sparkles, titleKey: 'step3Title', descKey: 'step3Desc' },
  { icon: Heart, titleKey: 'step4Title', descKey: 'step4Desc' },
] as const;

const SCOPE_KEYS = ['scope1', 'scope2', 'scope3', 'scope4', 'scope5', 'scope6', 'scope7'] as const;

export default function BeforeYouBuyPage() {
  const t = useTranslations('dashboard');
  const describeError = useDescribeError();
  const [registered, setRegistered] = useState<boolean | null>(null);
  const [registering, setRegistering] = useState(false);

  useEffect(() => {
    let cancelled = false;
    api
      .get<{ registered: boolean }>(`/users/me/feature-interest?feature=${FEATURE_KEY}`)
      .then((res) => {
        if (!cancelled) setRegistered(res.registered);
      })
      .catch(() => {
        if (!cancelled) setRegistered(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleNotify = async () => {
    setRegistering(true);
    try {
      await api.post('/users/me/feature-interest', { feature: FEATURE_KEY });
      setRegistered(true);
      toast.success(t('beforeYouBuy.registered'));
    } catch (error) {
      toast.error(describeError(error, t('beforeYouBuy.registerFailed')));
    } finally {
      setRegistering(false);
    }
  };

  return (
    <div className="space-y-8 pb-4">
      <section className="grid items-center gap-8 lg:grid-cols-2">
        <div className="animate-fade-up">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-primary/10 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-primary">
            <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
            {t('beforeYouBuy.badge')}
          </span>
          <h1 className="mt-4 font-serif text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl">
            {t('beforeYouBuy.heading')}
          </h1>
          <p className="mt-3 font-serif text-2xl italic leading-snug text-primary">{t('beforeYouBuy.heroHeadline')}</p>
          <p className="mt-4 max-w-lg leading-relaxed text-muted-foreground">{t('beforeYouBuy.heroDescription')}</p>
          <div className="mt-7">
            {registered ? (
              <Button size="lg" disabled className="gap-2">
                <Check className="h-4 w-4" aria-hidden="true" />
                {t('beforeYouBuy.registered')}
              </Button>
            ) : (
              <Button size="lg" onClick={handleNotify} disabled={registering || registered === null} className="gap-2">
                {registering ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <BellRing className="h-4 w-4" aria-hidden="true" />}
                {t('beforeYouBuy.notifyMe')}
              </Button>
            )}
          </div>
        </div>

        <div className="group relative animate-fade-up overflow-hidden rounded-[2rem] border shadow-xl [animation-delay:120ms]">
          <Image
            src="/features/web/virtual-try-on.jpg"
            alt="Individual clothing pieces on a clean white background: knitwear, shirt, denim jacket, trousers, sneakers and a handbag"
            width={1400}
            height={788}
            priority
            className="h-auto w-full object-cover transition-transform duration-700 group-hover:scale-[1.02]"
          />
          <span className="absolute left-4 top-4 rounded-full bg-black/55 px-3 py-1 text-xs font-medium text-white backdrop-blur">
            {t('beforeYouBuy.badge')}
          </span>
        </div>
      </section>

      <section aria-labelledby="byb-steps-title">
        <h2 id="byb-steps-title" className="font-serif text-2xl font-semibold tracking-tight sm:text-3xl">
          {t('beforeYouBuy.stepsTitle')}
        </h2>
        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((step, index) => {
            const Icon = step.icon;
            return (
              <Card key={step.titleKey} className="group transition-all duration-300 hover:-translate-y-1 hover:shadow-md">
                <CardContent className="space-y-3 py-6">
                  <div className="flex items-center justify-between">
                    <span className="grid h-11 w-11 place-items-center rounded-full bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110">
                      <Icon className="h-5 w-5" aria-hidden="true" />
                    </span>
                    <span className="font-serif text-4xl font-semibold text-primary/20" aria-hidden="true">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                  </div>
                  <h3 className="font-serif text-lg font-semibold tracking-tight">{t(`beforeYouBuy.${step.titleKey}`)}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">{t(`beforeYouBuy.${step.descKey}`)}</p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      <section aria-labelledby="byb-scope-title" className="rounded-[2rem] border bg-secondary/40 p-6 sm:p-8">
        <h2 id="byb-scope-title" className="font-serif text-2xl font-semibold tracking-tight">
          {t('beforeYouBuy.scopeTitle')}
        </h2>
        <ul className="mt-4 grid gap-x-8 gap-y-2.5 text-sm text-muted-foreground sm:grid-cols-2">
          {SCOPE_KEYS.map((key) => (
            <li key={key} className="flex items-start gap-2">
              <Check className={cn('mt-0.5 h-4 w-4 shrink-0 text-primary')} aria-hidden="true" />
              {t(`beforeYouBuy.${key}`)}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
