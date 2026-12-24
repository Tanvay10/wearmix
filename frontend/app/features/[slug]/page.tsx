import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowRight, ArrowUpRight, Check, ChevronRight, Sparkles } from 'lucide-react';

import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath, getFeaturePage } from '@/lib/seo/feature-pages';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');

interface PageProps {
  params: { slug: string };
}

export function generateStaticParams() {
  return FEATURE_PAGES.map((page) => ({ slug: page.slug }));
}

export function generateMetadata({ params }: PageProps): Metadata {
  const page = getFeaturePage(params.slug);
  if (!page) return {};

  return {
    title: page.metaTitle,
    description: page.metaDescription,
    keywords: page.keywords,
    alternates: { canonical: featurePath(page) },
    openGraph: {
      type: 'article',
      url: `${SITE_URL}${featurePath(page)}`,
      siteName: 'WearMix',
      title: page.metaTitle,
      description: page.metaDescription,
      images: [{ url: '/marketing/og-home.png', width: 1200, height: 630, alt: page.imageAlt }],
    },
    twitter: {
      card: 'summary_large_image',
      title: page.metaTitle,
      description: page.metaDescription,
      images: ['/marketing/og-home.png'],
    },
    robots: { index: true, follow: true },
  };
}

const HOW_STEPS = [
  {
    title: 'Photograph your pieces',
    body: 'Add garments with a quick photo. Category, colour and fabric are read for you.',
  },
  {
    title: 'Build combinations by occasion',
    body: 'Ask for looks for your event and preview full combinations from your own closet.',
  },
  {
    title: 'Save and reuse',
    body: 'Keep the winners in your outfit history and wear them again with one tap.',
  },
];

export default function FeaturePage({ params }: PageProps) {
  const page = getFeaturePage(params.slug);
  if (!page) notFound();

  const related = FEATURE_PAGES.filter((candidate) => candidate.slug !== page.slug).slice(0, 3);

  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'WebPage',
        name: page.metaTitle,
        description: page.metaDescription,
        url: `${SITE_URL}${featurePath(page)}`,
        isPartOf: { '@type': 'WebSite', name: 'WearMix', url: `${SITE_URL}/` },
        about: { '@type': 'Thing', name: page.navLabel },
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Home', item: `${SITE_URL}/` },
          { '@type': 'ListItem', position: 2, name: 'Outfit ideas & features', item: `${SITE_URL}/features` },
          { '@type': 'ListItem', position: 3, name: page.navLabel, item: `${SITE_URL}${featurePath(page)}` },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: page.faqs.map((faq) => ({
          '@type': 'Question',
          name: faq.question,
          acceptedAnswer: { '@type': 'Answer', text: faq.answer },
        })),
      },
    ],
  };

  return (
    <>
      <MarketingHeader />

      <main>
        {/* Breadcrumbs */}
        <nav aria-label="Breadcrumb" className="mx-auto max-w-6xl px-4 pt-6 sm:px-6">
          <ol className="flex flex-wrap items-center gap-1 text-sm text-muted-foreground">
            <li>
              <Link href="/" className="transition-colors hover:text-foreground">
                Home
              </Link>
            </li>
            <li aria-hidden="true">
              <ChevronRight className="h-3.5 w-3.5" />
            </li>
            <li>
              <Link href="/features" className="transition-colors hover:text-foreground">
                Outfit ideas &amp; features
              </Link>
            </li>
            <li aria-hidden="true">
              <ChevronRight className="h-3.5 w-3.5" />
            </li>
            <li aria-current="page" className="font-medium text-foreground">
              {page.navLabel}
            </li>
          </ol>
        </nav>

        {/* Hero */}
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-10 sm:px-6 lg:grid-cols-2 lg:py-16">
          <div className="animate-fade-up">
            <p className="eyebrow mb-4 flex items-center gap-2">
              <Sparkles className="h-4 w-4" aria-hidden="true" />
              {page.eyebrow}
            </p>
            <h1 className="page-title max-w-xl text-4xl sm:text-5xl">{page.h1}</h1>
            <p className="mt-5 max-w-xl text-lg leading-relaxed text-muted-foreground">{page.intro[0]}</p>
            <div className="mt-7 flex flex-col gap-3 sm:flex-row">
              <Link href="/signup" className={buttonVariants({ size: 'lg' })}>
                Turn your wardrobe digital
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
              <Link href="/features" className={buttonVariants({ variant: 'outline', size: 'lg' })}>
                Browse all outfit ideas
              </Link>
            </div>
          </div>
          <div className="animate-fade-up overflow-hidden rounded-[2rem] border bg-card shadow-lg [animation-delay:120ms]">
            <Image
              src={page.image}
              alt={page.imageAlt}
              width={1200}
              height={900}
              priority
              className="h-auto w-full transition-transform duration-700 hover:scale-[1.02]"
            />
          </div>
        </section>

        {/* Intro continued + highlights */}
        <section className="border-y bg-secondary/40" aria-labelledby="why-title">
          <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:py-16">
            <div className="reveal-scroll max-w-3xl">
              <h2 id="why-title" className="page-title text-3xl">
                Why WearMix works for this
              </h2>
              <p className="mt-4 text-lg leading-relaxed text-muted-foreground">{page.intro[1]}</p>
            </div>
            <div className="mt-8 grid gap-4 sm:grid-cols-2">
              {page.highlights.map((highlight) => (
                <article
                  key={highlight.title}
                  className="group rounded-2xl border bg-card p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <h3 className="font-semibold">{highlight.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{highlight.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* Tips + how it works */}
        <section className="mx-auto grid max-w-6xl gap-10 px-4 py-12 sm:px-6 lg:grid-cols-2 lg:py-16">
          <div className="reveal-scroll rounded-2xl border bg-card p-6 shadow-sm">
            <h2 className="page-title text-2xl sm:text-3xl">{page.tipsTitle}</h2>
            <ul className="mt-5 space-y-3 text-sm leading-relaxed text-muted-foreground">
              {page.tips.map((tip) => (
                <li key={tip} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                  {tip}
                </li>
              ))}
            </ul>
          </div>

          <div className="reveal-scroll">
            <h2 className="page-title text-2xl sm:text-3xl">How WearMix works</h2>
            <ol className="mt-5 space-y-4">
              {HOW_STEPS.map((step, index) => (
                <li
                  key={step.title}
                  className="flex gap-4 rounded-2xl border bg-card p-4 shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
                >
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary font-serif text-base font-bold text-primary-foreground">
                    {index + 1}
                  </span>
                  <span>
                    <span className="block font-semibold">{step.title}</span>
                    <span className="mt-1 block text-sm leading-relaxed text-muted-foreground">{step.body}</span>
                  </span>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-4xl px-4 pb-14 sm:px-6" aria-labelledby="feature-faq-title">
          <h2 id="feature-faq-title" className="page-title text-3xl">
            {page.navLabel} — common questions
          </h2>
          <div className="reveal-scroll mt-6 divide-y rounded-2xl border bg-card">
            {page.faqs.map((faq) => (
              <details key={faq.question} className="group px-5 py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">
                  {faq.question}
                  <span
                    className="text-xl leading-none text-muted-foreground transition-transform duration-300 group-open:rotate-45"
                    aria-hidden="true"
                  >
                    +
                  </span>
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{faq.answer}</p>
              </details>
            ))}
          </div>
        </section>

        {/* Related */}
        <section className="mx-auto max-w-6xl px-4 pb-14 sm:px-6" aria-labelledby="related-title">
          <h2 id="related-title" className="page-title text-2xl sm:text-3xl">
            Keep exploring
          </h2>
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            {related.map((candidate) => (
              <Link
                key={candidate.slug}
                href={featurePath(candidate)}
                className="group flex items-start justify-between gap-3 rounded-2xl border bg-card p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
              >
                <span>
                  <span className="block font-semibold leading-snug">{candidate.navLabel}</span>
                  <span className="mt-1.5 block text-sm leading-relaxed text-muted-foreground">
                    {candidate.summary}
                  </span>
                </span>
                <ArrowUpRight
                  className="mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                  aria-hidden="true"
                />
              </Link>
            ))}
          </div>
        </section>
      </main>

      <MarketingFooter />

      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
