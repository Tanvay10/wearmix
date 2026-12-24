import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowRight, ArrowUpRight } from 'lucide-react';

import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';
import { STYLE_GUIDES, styleGuidePath } from '@/lib/seo/style-guides';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');

const PAGE_TITLE = 'Style Guides — Outfit Advice From WearMix';
const PAGE_DESCRIPTION =
  'Practical style guides from WearMix: build a digital wardrobe, organize your closet, create more outfits from clothes you own, dress for a first date, plan weekly outfits and recreate Pinterest looks.';

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  keywords: [
    'style guides',
    'how to build a digital wardrobe',
    'capsule wardrobe guide',
    'what to wear on a first date',
    'how to plan weekly outfits',
    'recreate pinterest outfits',
  ],
  alternates: { canonical: '/style-guides' },
  openGraph: {
    type: 'website',
    url: `${SITE_URL}/style-guides`,
    siteName: 'WearMix',
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    images: [{ url: '/marketing/og-home.png', width: 1200, height: 630, alt: 'WearMix style guides' }],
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
        { '@type': 'ListItem', position: 2, name: 'Style guides', item: `${SITE_URL}/style-guides` },
      ],
    },
    {
      '@type': 'ItemList',
      name: 'WearMix style guides',
      itemListElement: STYLE_GUIDES.map((guide, index) => ({
        '@type': 'ListItem',
        position: index + 1,
        name: guide.title,
        url: `${SITE_URL}${styleGuidePath(guide)}`,
      })),
    },
  ],
};

export default function StyleGuidesPage() {
  return (
    <>
      <MarketingHeader />

      <main>
        <section className="mx-auto max-w-7xl px-4 pt-12 sm:px-6 lg:pt-16">
          <div className="animate-fade-up max-w-3xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Style guides
            </p>
            <h1 className="font-serif text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl">
              Dress better, starting with what you own.
            </h1>
            <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted-foreground">
              Practical, honest styling advice — building a digital wardrobe, organising your
              closet, first-date dressing, weekly outfit planning and turning saved pins into real
              outfits. Every guide ends with the WearMix feature that puts it into practice.
            </p>
            <Link href="/signup" className={buttonVariants({ size: 'lg', className: 'mt-8' })}>
              Build my digital wardrobe
              <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6" aria-label="All style guides">
          <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {STYLE_GUIDES.map((guide, index) => (
              <li key={guide.slug} className="reveal-scroll">
                <Link
                  href={styleGuidePath(guide)}
                  className="group flex h-full flex-col overflow-hidden rounded-[1.75rem] border bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <span className="relative block aspect-[16/10] overflow-hidden">
                    <Image
                      src={guide.image}
                      alt={guide.imageAlt}
                      fill
                      sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 400px"
                      className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.04]"
                    />
                  </span>
                  <span className="flex flex-1 flex-col p-5">
                    <span className="flex items-center justify-between">
                      <span className="text-xs font-semibold uppercase tracking-[0.14em] text-primary">
                        Guide {String(index + 1).padStart(2, '0')}
                      </span>
                      <ArrowUpRight
                        className="h-4 w-4 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                        aria-hidden="true"
                      />
                    </span>
                    <span className="mt-3 font-serif text-xl font-semibold leading-snug">{guide.title}</span>
                    <span className="mt-2 text-sm leading-relaxed text-muted-foreground">{guide.summary}</span>
                    <span className="mt-4 text-sm font-medium text-primary">Read the guide</span>
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      </main>

      <MarketingFooter />

      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
