import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, Heart, Lock, Sparkles } from 'lucide-react';

import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';

export const metadata: Metadata = {
  title: 'About WearMix — Built by InsideKode',
  description:
    'WearMix is an AI-powered digital wardrobe and outfit planner made by InsideKode (insidekode.in). Learn why we built it and how to get in touch.',
  alternates: { canonical: '/about' },
  openGraph: {
    type: 'website',
    title: 'About WearMix — Built by InsideKode',
    description:
      'WearMix is an AI-powered digital wardrobe and outfit planner made by InsideKode (insidekode.in).',
    images: [{ url: '/marketing/og-home.png', width: 1200, height: 630, alt: 'WearMix' }],
  },
};

const VALUES = [
  {
    icon: Sparkles,
    title: 'Useful over flashy',
    body: 'AI should save you time, not add another app to maintain. Every feature has to make getting dressed easier.',
  },
  {
    icon: Lock,
    title: 'Your closet is yours',
    body: 'Your photos and outfits belong to you. We only use them to provide the features you ask for.',
  },
  {
    icon: Heart,
    title: 'Wear what you own',
    body: 'The most sustainable wardrobe is the one already hanging in your closet. WearMix helps you use it better.',
  },
];

export default function AboutPage() {
  return (
    <>
      <MarketingHeader />

      <main>
        <section className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:py-20">
          <p className="eyebrow">About</p>
          <h1 className="page-title mt-3 text-4xl sm:text-5xl">About WearMix</h1>
          <p className="mt-6 max-w-2xl text-lg leading-relaxed text-muted-foreground">
            WearMix is an AI-powered digital wardrobe and outfit planner. We built it for the
            everyday problem of standing in front of a full closet with nothing to wear: your clothes
            are all there, but the ideas aren’t. WearMix turns what you own into a searchable digital
            closet that suggests outfits, remembers what you wore and helps you plan ahead.
          </p>

          <div className="mt-10 rounded-2xl border bg-card p-6 shadow-sm sm:p-8">
            <h2 className="text-xl font-semibold">Owned and built by InsideKode</h2>
            <p className="mt-3 text-sm leading-relaxed text-muted-foreground">
              WearMix is a product of{' '}
              <a
                href="https://insidekode.in"
                className="font-medium text-foreground underline-offset-4 hover:underline"
              >
                InsideKode
              </a>
              , a software studio that builds thoughtful products for everyday life. InsideKode
              designs, develops and operates WearMix.
            </p>
            <div className="mt-5 flex flex-col gap-3 sm:flex-row">
              <a
                href="https://insidekode.in/contact"
                className={buttonVariants({ size: 'default' })}
              >
                Contact InsideKode
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </a>
              <a
                href="https://insidekode.in"
                className={buttonVariants({ variant: 'outline', size: 'default' })}
              >
                Visit insidekode.in
              </a>
            </div>
          </div>

          <section className="mt-12" aria-labelledby="values-title">
            <h2 id="values-title" className="page-title text-2xl sm:text-3xl">
              What we care about
            </h2>
            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              {VALUES.map((value) => {
                const Icon = value.icon;
                return (
                  <article key={value.title} className="rounded-2xl border bg-card p-5 shadow-sm">
                    <Icon className="mb-3 h-5 w-5 text-primary" aria-hidden="true" />
                    <h3 className="font-semibold">{value.title}</h3>
                    <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{value.body}</p>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="mt-12 rounded-2xl border bg-secondary/40 p-6 sm:p-8" aria-labelledby="about-cta-title">
            <h2 id="about-cta-title" className="font-serif text-2xl font-semibold tracking-tight">
              Ready to see your wardrobe differently?
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Start digitizing your closet and get your first outfit ideas in minutes.
            </p>
            <Link href="/login" className={buttonVariants({ size: 'default', className: 'mt-5' })}>
              Turn your wardrobe digital
              <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
            </Link>
          </section>

          <p className="mt-10 text-sm text-muted-foreground">
            Read our{' '}
            <Link href="/privacy" className="font-medium text-foreground underline-offset-4 hover:underline">
              Privacy Policy
            </Link>{' '}
            and{' '}
            <Link href="/terms" className="font-medium text-foreground underline-offset-4 hover:underline">
              Terms &amp; Conditions
            </Link>
            .
          </p>
        </section>
      </main>

      <MarketingFooter />
    </>
  );
}
