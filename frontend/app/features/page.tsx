import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowRight, ArrowUpRight } from 'lucide-react';

import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { OutfitCarousel } from '@/components/outfit-carousel';
import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');

const PAGE_TITLE = 'Outfit Ideas & Features — AI Digital Wardrobe | WearMix';
const PAGE_DESCRIPTION =
  'Explore WearMix outfit ideas and features: date outfits, Pinterest outfit recreations, office looks, wedding guest outfits, a digital wardrobe, virtual try-on and an outfit planner — all from clothes you own.';

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  keywords: [
    'outfit ideas',
    'date outfit ideas',
    'pinterest outfit ideas',
    'office outfit ideas',
    'wedding guest outfit ideas',
    'digital wardrobe app',
    'virtual try on',
    'ai outfit suggestions',
    'outfit planner',
  ],
  alternates: { canonical: '/features' },
  openGraph: {
    type: 'website',
    url: `${SITE_URL}/features`,
    siteName: 'WearMix',
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    images: [{ url: '/marketing/og-home.png', width: 1200, height: 630, alt: 'WearMix outfit ideas and features' }],
  },
  twitter: {
    card: 'summary_large_image',
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    images: ['/marketing/og-home.png'],
  },
  robots: { index: true, follow: true },
};

const jsonLd = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'BreadcrumbList',
      itemListElement: [
        { '@type': 'ListItem', position: 1, name: 'Home', item: `${SITE_URL}/` },
        { '@type': 'ListItem', position: 2, name: 'Outfit ideas & features', item: `${SITE_URL}/features` },
      ],
    },
    {
      '@type': 'ItemList',
      name: 'WearMix outfit ideas and features',
      itemListElement: FEATURE_PAGES.map((page, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: page.navLabel,
        url: `${SITE_URL}${featurePath(page)}`,
      })),
    },
  ],
};

export default function FeaturesHubPage() {
  return (
    <>
      <MarketingHeader />

      <main>
        {/* Editorial intro */}
        <section className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:pt-16">
          <div className="animate-fade-up max-w-3xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Outfit ideas &amp; features
            </p>
            <h1 className="font-serif text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl lg:text-6xl">
              The runway is your wardrobe.
            </h1>
            <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted-foreground">
              Date nights, Pinterest boards, office weeks, weddings — WearMix recommends outfits
              using clothes you already own. Swipe through the showcase, then explore the feature
              behind each look.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link href="/signup" className={buttonVariants({ size: 'lg' })}>
                Turn your wardrobe digital
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
              <Link href="/#how-it-works" className={buttonVariants({ variant: 'outline', size: 'lg' })}>
                See how it works
              </Link>
            </div>
          </div>
        </section>

        {/* Animated fashion carousel */}
        <section className="mx-auto max-w-7xl px-4 pt-10 sm:px-6 lg:pt-14" aria-label="WearMix feature showcase">
          <OutfitCarousel />
        </section>

        {/* Discover your style */}
        <section
          className="mx-auto grid max-w-7xl items-start gap-10 px-4 py-16 sm:px-6 lg:grid-cols-[1.1fr_0.9fr] lg:py-24"
          aria-labelledby="discover-title"
        >
          <div className="reveal-scroll">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Discover your style
            </p>
            <h2 id="discover-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              Every occasion, already hanging in your closet.
            </h2>
            <p className="mt-4 max-w-xl text-lg leading-relaxed text-muted-foreground">
              No shopping haul required. WearMix digitizes your wardrobe, then builds date looks,
              office outfits, wedding guest combinations and everyday uniforms from the pieces you
              own — and lets you preview each one before you wear it.
            </p>

            <ul className="mt-8 divide-y border-y">
              {FEATURE_PAGES.map((page, index) => (
                <li key={page.slug}>
                  <Link
                    href={featurePath(page)}
                    className="group flex items-center gap-4 py-3.5 transition-colors hover:text-primary"
                  >
                    <span className="w-8 shrink-0 text-xs font-semibold tracking-[0.14em] text-muted-foreground">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                    <span className="flex-1">
                      <span className="block font-serif text-lg font-semibold leading-snug">{page.navLabel}</span>
                      <span className="mt-0.5 block text-sm text-muted-foreground">{page.summary}</span>
                    </span>
                    <ArrowUpRight
                      className="h-5 w-5 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                      aria-hidden="true"
                    />
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="reveal-scroll">
            <div className="group overflow-hidden rounded-[2rem] border bg-card shadow-lg">
              <Image
                src="/features/web/digital-wardrobe.jpg"
                alt="A minimalist wardrobe rail with shirts, knitwear, blazers and dresses neatly organized, shoes and folded knits below"
                width={1400}
                height={788}
                className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
              />
            </div>
            <div className="mt-6 rounded-[2rem] bg-primary px-6 py-8 text-primary-foreground shadow-lg sm:px-8">
              <h3 className="font-serif text-2xl font-semibold tracking-tight sm:text-3xl">
                Your closet, styled.
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-primary-foreground/90">
                Photograph your clothes once and WearMix starts suggesting outfits for dates, work
                and everything between — from pieces you already own.
              </p>
              <Link href="/signup" className={buttonVariants({ variant: 'secondary', size: 'lg', className: 'mt-5' })}>
                Turn your wardrobe digital
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </section>
      </main>

      <MarketingFooter />

      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
