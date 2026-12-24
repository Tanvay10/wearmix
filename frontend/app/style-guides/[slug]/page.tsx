import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowRight, ArrowUpRight, Check, ChevronRight } from 'lucide-react';

import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath, getFeaturePage } from '@/lib/seo/feature-pages';
import { STYLE_GUIDES, getStyleGuide, styleGuidePath } from '@/lib/seo/style-guides';

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app').replace(/\/$/, '');
const PUBLISHED_DATE = '2026-12-24';

interface PageProps {
  params: { slug: string };
}

export function generateStaticParams() {
  return STYLE_GUIDES.map((guide) => ({ slug: guide.slug }));
}

export function generateMetadata({ params }: PageProps): Metadata {
  const guide = getStyleGuide(params.slug);
  if (!guide) return {};

  return {
    title: guide.metaTitle,
    description: guide.metaDescription,
    keywords: guide.keywords,
    alternates: { canonical: styleGuidePath(guide) },
    openGraph: {
      type: 'article',
      url: `${SITE_URL}${styleGuidePath(guide)}`,
      siteName: 'WearMix',
      title: guide.metaTitle,
      description: guide.metaDescription,
      publishedTime: PUBLISHED_DATE,
      authors: [`${SITE_URL}/about`],
      images: [{ url: '/marketing/og-home.png', width: 1200, height: 630, alt: guide.imageAlt }],
    },
    twitter: {
      card: 'summary_large_image',
      title: guide.metaTitle,
      description: guide.metaDescription,
      images: ['/marketing/og-home.png'],
    },
    robots: { index: true, follow: true },
  };
}

export default function StyleGuidePage({ params }: PageProps) {
  const guide = getStyleGuide(params.slug);
  if (!guide) notFound();

  const feature = getFeaturePage(guide.relatedFeatureSlug) ?? FEATURE_PAGES[0];
  const related = STYLE_GUIDES.filter((candidate) => candidate.slug !== guide.slug).slice(0, 3);

  const jsonLd = {
    '@context': 'https://schema.org',
    '@graph': [
      {
        '@type': 'Article',
        headline: guide.title,
        description: guide.metaDescription,
        image: `${SITE_URL}${guide.image}`,
        datePublished: PUBLISHED_DATE,
        dateModified: PUBLISHED_DATE,
        author: { '@type': 'Organization', name: 'InsideKode', url: 'https://insidekode.in' },
        publisher: {
          '@type': 'Organization',
          name: 'InsideKode',
          logo: { '@type': 'ImageObject', url: `${SITE_URL}/icon-192.png` },
        },
        mainEntityOfPage: `${SITE_URL}${styleGuidePath(guide)}`,
      },
      {
        '@type': 'BreadcrumbList',
        itemListElement: [
          { '@type': 'ListItem', position: 1, name: 'Home', item: `${SITE_URL}/` },
          { '@type': 'ListItem', position: 2, name: 'Style guides', item: `${SITE_URL}/style-guides` },
          { '@type': 'ListItem', position: 3, name: guide.title, item: `${SITE_URL}${styleGuidePath(guide)}` },
        ],
      },
      {
        '@type': 'FAQPage',
        mainEntity: guide.faqs.map((faq) => ({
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
        <nav aria-label="Breadcrumb" className="mx-auto max-w-7xl px-4 pt-6 sm:px-6">
          <ol className="flex flex-wrap items-center gap-1 text-sm text-muted-foreground">
            <li>
              <Link href="/" className="transition-colors hover:text-foreground">Home</Link>
            </li>
            <li aria-hidden="true"><ChevronRight className="h-3.5 w-3.5" /></li>
            <li>
              <Link href="/style-guides" className="transition-colors hover:text-foreground">Style guides</Link>
            </li>
            <li aria-hidden="true"><ChevronRight className="h-3.5 w-3.5" /></li>
            <li aria-current="page" className="font-medium text-foreground">{guide.title}</li>
          </ol>
        </nav>

        <article className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:py-14">
          <header className="animate-fade-up max-w-3xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Style guide
            </p>
            <h1 className="font-serif text-4xl font-semibold leading-[1.05] tracking-tight sm:text-5xl">{guide.title}</h1>
            {guide.intro.map((paragraph) => (
              <p key={paragraph} className="mt-5 text-lg leading-relaxed text-muted-foreground">
                {paragraph}
              </p>
            ))}
          </header>

          <div className="group mt-10 overflow-hidden rounded-[2rem] border bg-card shadow-lg">
            <Image
              src={guide.image}
              alt={guide.imageAlt}
              width={1400}
              height={900}
              priority
              className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
            />
          </div>

          <div className="mt-12 grid gap-10 lg:grid-cols-[1fr_320px]">
            <div className="max-w-3xl">
              {guide.sections.map((section) => (
                <section key={section.heading} className="reveal-scroll mb-10">
                  <h2 className="font-serif text-2xl font-semibold tracking-tight sm:text-3xl">{section.heading}</h2>
                  {section.paragraphs.map((paragraph) => (
                    <p key={paragraph} className="mt-4 leading-relaxed text-muted-foreground">
                      {paragraph}
                    </p>
                  ))}
                  {section.bullets && (
                    <ul className="mt-4 space-y-2.5 text-muted-foreground">
                      {section.bullets.map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2 leading-relaxed">
                          <Check className="mt-1 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                          {bullet}
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))}

              <section aria-labelledby="guide-faq-title">
                <h2 id="guide-faq-title" className="font-serif text-2xl font-semibold tracking-tight sm:text-3xl">
                  Common questions
                </h2>
                <div className="mt-5 divide-y rounded-[1.5rem] border bg-card">
                  {guide.faqs.map((faq) => (
                    <details key={faq.question} className="group px-5 py-4">
                      <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">
                        {faq.question}
                        <span className="text-xl leading-none text-muted-foreground transition-transform duration-300 group-open:rotate-45" aria-hidden="true">
                          +
                        </span>
                      </summary>
                      <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{faq.answer}</p>
                    </details>
                  ))}
                </div>
              </section>
            </div>

            <aside className="space-y-6 lg:sticky lg:top-24 lg:self-start" aria-label="Related">
              {feature && (
                <div className="rounded-[1.5rem] bg-primary p-6 text-primary-foreground shadow-md">
                  <h2 className="font-serif text-xl font-semibold tracking-tight">Put it into practice</h2>
                  <p className="mt-2 text-sm leading-relaxed text-primary-foreground/90">{feature.summary}</p>
                  <Link href={featurePath(feature)} className={buttonVariants({ variant: 'secondary', className: 'mt-5 w-full' })}>
                    Explore {feature.navLabel}
                    <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                  </Link>
                  <Link href="/signup" className="mt-3 block text-center text-sm font-medium underline-offset-4 hover:underline">
                    Or create your free wardrobe
                  </Link>
                </div>
              )}

              <div className="rounded-[1.5rem] border bg-card p-6 shadow-sm">
                <h2 className="font-semibold">More style guides</h2>
                <ul className="mt-4 space-y-3">
                  {related.map((candidate) => (
                    <li key={candidate.slug}>
                      <Link href={styleGuidePath(candidate)} className="group flex items-start justify-between gap-3">
                        <span className="text-sm font-medium leading-snug group-hover:text-primary">{candidate.title}</span>
                        <ArrowUpRight className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary" aria-hidden="true" />
                      </Link>
                    </li>
                  ))}
                </ul>
                <Link href="/style-guides" className="mt-5 inline-block text-sm font-medium text-primary underline-offset-4 hover:underline">
                  Browse all style guides
                </Link>
              </div>
            </aside>
          </div>
        </article>
      </main>

      <MarketingFooter />

      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
