import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowRight, ArrowUpRight, Check } from 'lucide-react';

import { ClothingShowcase } from '@/components/clothing-showcase';
import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath, getFeaturePage } from '@/lib/seo/feature-pages';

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

const CORE_FEATURES = [
  {
    slug: 'digital-wardrobe',
    displayTitle: 'Digital Wardrobe',
    image: '/wearmix-fashion-images/web/digital-wardrobe-grid.jpg',
    imageAlt: 'Organized digital wardrobe flat lay with folded shirts, sweaters, jackets, trousers, shoes and handbags arranged by category',
  },
  {
    slug: 'ai-outfit-suggestions',
    displayTitle: 'AI Outfit Suggestions',
    image: '/features/web/ai-outfit-suggestions.jpg',
    imageAlt: 'Neutral outfit flat lay with a cream knit sweater, beige tailored trousers, white sneakers, sunglasses and a brown handbag',
  },
  {
    slug: 'outfit-planner',
    displayTitle: 'Outfit Planner',
    image: '/features/web/outfit-planner.jpg',
    imageAlt: 'Four planned outfits laid out in panels: a casual hoodie look, an office blazer look, a lilac evening dress and a relaxed shirt outfit',
  },
  {
    slug: 'virtual-try-on',
    displayTitle: 'Outfit Preview',
    image: '/features/web/virtual-try-on.jpg',
    imageAlt: 'Individual wardrobe essentials on a white background: cream knit, white shirt, denim jacket, beige trousers, sneakers, handbag, sunglasses and watch',
  },
];

const WHY_BENEFITS = [
  'Discover forgotten clothes',
  'Create new combinations',
  'Organize your wardrobe',
  'Plan outfits in advance',
  'Make better use of what you own',
];

const FAQS = [
  {
    question: 'What is WearMix?',
    answer:
      'WearMix is an AI-powered digital wardrobe and outfit planner by InsideKode. You photograph the clothes you own, and WearMix organizes them into a searchable digital closet that suggests outfits, previews combinations and tracks what you wear.',
  },
  {
    question: 'How do AI outfit suggestions work?',
    answer:
      'Each garment you photograph is analysed for category, colour, fabric and season. When you ask for a look — for work, a date or a wedding — WearMix matches pieces from your own wardrobe that work together, and you can preview, swap and save the combination.',
  },
  {
    question: 'How do I upload my clothes?',
    answer:
      'There are two ways in the Add Item dialog. Bulk upload: select many clothing photos at once and AI analyzes and auto-tags each garment, saving it straight to your wardrobe (details can be edited later). Single item: add garments one by one, each with its own photo.',
  },
  {
    question: 'Can WearMix suggest outfits using my wardrobe?',
    answer:
      'Yes — that is the point. Suggestions are built from your digitized clothes rather than shopping listings, so every idea is wearable today without buying anything new.',
  },
  {
    question: 'Is WearMix free to use?',
    answer:
      'You can create an account and start digitizing your wardrobe for free. AI features run on a free allowance, and inviting friends who join can earn additional uses.',
  },
  {
    question: 'What happens to my uploaded clothing photos?',
    answer:
      'Your photos become part of your private wardrobe and are used to provide the features you request. Photos submitted for AI analysis are processed to return your results, and the Privacy Policy explains exactly what is stored and how it is used.',
  },
];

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
    {
      '@type': 'FAQPage',
      mainEntity: FAQS.map((faq) => ({
        '@type': 'Question',
        name: faq.question,
        acceptedAnswer: { '@type': 'Answer', text: faq.answer },
      })),
    },
  ],
};

export default function FeaturesHubPage() {
  return (
    <>
      <MarketingHeader />

      <main>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 pb-14 pt-12 sm:px-6 lg:grid-cols-2 lg:pb-20 lg:pt-20">
            <div className="animate-fade-up">
              <p className="eyebrow mb-5 flex items-center gap-3">
                <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                Discover WearMix
              </p>
              <h1 className="font-serif text-5xl font-semibold leading-[1.02] tracking-tight sm:text-6xl">
                Everything in your wardrobe.{' '}
                <em className="italic text-primary">More ways to wear it.</em>
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground">
                From organizing your clothes to discovering new combinations, meet your personal
                AI wardrobe assistant.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="#core-features" className={buttonVariants({ size: 'lg' })}>
                  Explore features
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
                <Link href="/#how-it-works" className={buttonVariants({ variant: 'outline', size: 'lg' })}>
                  See how it works
                </Link>
              </div>
            </div>

            <div className="relative animate-fade-up [animation-delay:120ms]">
              <div className="group relative aspect-[4/3] overflow-hidden rounded-[2rem] border bg-card shadow-xl">
                <Image
                  src="/wearmix-fashion-images/web/digital-wardrobe-grid.jpg"
                  alt="Organized wardrobe flat lay with folded shirts, sweaters, jackets, trousers, shoes and handbags arranged by category"
                  fill
                  priority
                  sizes="(max-width: 1024px) 100vw, 620px"
                  className="object-cover transition-transform duration-700 group-hover:scale-[1.02]"
                />
              </div>
              <div className="absolute -left-3 bottom-10 hidden w-40 -rotate-3 sm:block lg:-left-8" aria-hidden="true">
                <div className="garment-float overflow-hidden rounded-2xl border bg-white p-2 shadow-xl">
                  <Image
                    src="/features/web/ai-outfit-suggestions.jpg"
                    alt=""
                    width={320}
                    height={180}
                    className="h-auto w-full rounded-lg object-cover"
                  />
                  <p className="px-1 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">A complete look, assembled</p>
                </div>
              </div>
              <div className="absolute -right-2 top-8 hidden w-36 rotate-3 sm:block lg:-right-5" aria-hidden="true">
                <div className="garment-float overflow-hidden rounded-2xl border bg-white p-2 shadow-xl" style={{ animationDelay: '0.8s' }}>
                  <Image
                    src="/wearmix-fashion-images/web/date-night-outfit.jpg"
                    alt=""
                    width={320}
                    height={180}
                    className="h-auto w-full rounded-lg object-cover"
                  />
                  <p className="px-1 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">Ready for date night</p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Core product features */}
        <section id="core-features" className="mx-auto max-w-7xl scroll-mt-20 px-4 py-14 sm:px-6 lg:py-20" aria-labelledby="core-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Core features
            </p>
            <h2 id="core-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              The product, piece by piece.
            </h2>
          </div>

          <div className="mt-12 space-y-16 lg:space-y-24">
            {CORE_FEATURES.flatMap((core, index) => {
              const page = getFeaturePage(core.slug);
              if (!page) return [];
              const flipped = index % 2 === 1;
              return (
                <article key={core.slug} className="grid items-center gap-8 lg:grid-cols-2 lg:gap-14">
                  <div className={`group reveal-scroll overflow-hidden rounded-[2rem] border bg-card shadow-lg ${flipped ? 'lg:order-2' : ''}`}>
                    <Image
                      src={core.image}
                      alt={core.imageAlt}
                      width={1400}
                      height={900}
                      className="h-auto w-full transition-transform duration-700 ease-out group-hover:scale-[1.03]"
                    />
                  </div>
                  <div className={`reveal-scroll ${flipped ? 'lg:order-1' : ''}`}>
                    <p className="font-serif text-6xl font-semibold leading-none text-primary/25" aria-hidden="true">
                      {String(index + 1).padStart(2, '0')}
                    </p>
                    <h3 className="mt-4 font-serif text-3xl font-semibold tracking-tight sm:text-4xl">{core.displayTitle}</h3>
                    <p className="mt-4 max-w-lg text-lg leading-relaxed">{page.summary}</p>
                    <p className="mt-3 max-w-lg leading-relaxed text-muted-foreground">{page.intro[0]}</p>
                    <Link href={featurePath(page)} className={buttonVariants({ size: 'lg', className: 'mt-7' })} aria-label={`Explore ${core.displayTitle}`}>
                      Explore {core.displayTitle}
                      <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                    </Link>
                  </div>
                </article>
              );
            })}
          </div>
        </section>

        {/* Clothing animation showcase */}
        <section className="border-y bg-secondary/40" aria-labelledby="animation-title">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24">
            <div className="reveal-scroll mx-auto max-w-2xl text-center">
              <p className="eyebrow mb-4">Clothing animation</p>
              <h2 id="animation-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                Watch an outfit come together.
              </h2>
              <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
                This is how WearMix thinks: individual pieces from your wardrobe, arranged into a
                complete look — shirt, trousers, shoes and accessories, in that order.
              </p>
            </div>
            <div className="reveal-scroll mx-auto mt-10 max-w-4xl">
              <ClothingShowcase />
            </div>
          </div>
        </section>

        {/* Style inspiration */}
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="inspiration-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              Style inspiration
            </p>
            <h2 id="inspiration-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              Explore outfit ideas for every occasion.
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
              Eleven guides, one principle: build the look from clothes you already own.
            </p>
          </div>

          <ul className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURE_PAGES.map((page, index) => (
              <li key={page.slug} className="reveal-scroll">
                <Link
                  href={featurePath(page)}
                  aria-label={`${page.slug === 'virtual-try-on' ? 'Virtual outfit preview' : page.navLabel} — explore the guide`}
                  className="group block h-full overflow-hidden rounded-[1.75rem] border bg-card shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <span className="relative block aspect-[16/10] overflow-hidden">
                    <Image
                      src={page.image}
                      alt={page.imageAlt}
                      fill
                      sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 400px"
                      className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.05]"
                    />
                    <span className="absolute left-4 top-4 rounded-full bg-white/85 px-3 py-1 text-xs font-semibold tracking-wide text-[#24211F] shadow-sm backdrop-blur" aria-hidden="true">
                      {String(index + 1).padStart(2, '0')}
                    </span>
                  </span>
                  <span className="block p-5">
                    <span className="flex items-start justify-between gap-3">
                      <span className="font-serif text-xl font-semibold leading-snug">
                        {page.slug === 'virtual-try-on' ? 'Virtual outfit preview' : page.navLabel}
                      </span>
                      <ArrowUpRight
                        className="mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                        aria-hidden="true"
                      />
                    </span>
                    <span className="mt-2 block text-sm leading-relaxed text-muted-foreground">{page.summary}</span>
                    <span className="mt-3 block text-sm font-medium text-primary">Explore guide</span>
                  </span>
                </Link>
              </li>
            ))}

            <li className="reveal-scroll">
              <div className="flex h-full flex-col justify-between rounded-[1.75rem] bg-[#F0E8F5] p-6 text-[#24211F] shadow-sm dark:bg-accent dark:text-accent-foreground">
                <div>
                  <h3 className="font-serif text-2xl font-semibold tracking-tight">Your wardrobe is the collection.</h3>
                  <p className="mt-3 text-sm leading-relaxed opacity-80">
                    Every guide above works with pieces you already own. Digitize your closet once
                    and start building looks.
                  </p>
                </div>
                <Link href="/signup" className={buttonVariants({ size: 'lg', className: 'mt-8 w-fit' })}>
                  Create your digital wardrobe
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
            </li>
          </ul>
        </section>

        {/* Why WearMix */}
        <section className="border-y bg-secondary/40" aria-labelledby="why-title">
          <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24">
            <div className="group reveal-scroll overflow-hidden rounded-[2rem] border shadow-lg">
              <Image
                src="/features/web/digital-wardrobe.jpg"
                alt="A minimalist wardrobe rail with shirts, knitwear, blazers and dresses organized on hangers, shoes and folded knits below"
                width={1400}
                height={900}
                className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
              />
            </div>
            <div className="reveal-scroll">
              <p className="eyebrow mb-4 flex items-center gap-3">
                <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                Why WearMix?
              </p>
              <h2 id="why-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                More outfits. Less unnecessary shopping.
              </h2>
              <ul className="mt-7 space-y-3.5">
                {WHY_BENEFITS.map((benefit) => (
                  <li key={benefit} className="flex items-start gap-3 text-base font-medium">
                    <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-accent text-accent-foreground">
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                    {benefit}
                  </li>
                ))}
              </ul>
              <Link href="/signup" className={buttonVariants({ size: 'lg', className: 'mt-8' })}>
                Start with your wardrobe
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="faq-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              FAQ
            </p>
            <h2 id="faq-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              Frequently asked questions.
            </h2>
          </div>
          <div className="reveal-scroll mt-8 divide-y rounded-[1.75rem] border bg-card">
            {FAQS.map((faq) => (
              <details key={faq.question} className="group px-6 py-4">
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

        {/* Final CTA */}
        <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6 lg:pb-24">
          <div className="reveal-scroll grid overflow-hidden rounded-[2rem] bg-primary shadow-lg lg:grid-cols-[1.1fr_0.9fr]">
            <div className="px-6 py-12 text-primary-foreground sm:px-10 lg:py-16">
              <h2 className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                Your wardrobe deserves a smarter stylist.
              </h2>
              <p className="mt-4 max-w-md leading-relaxed text-primary-foreground/90">
                Discover more combinations from the clothes you already own.
              </p>
              <Link href="/signup" className={buttonVariants({ variant: 'secondary', size: 'lg', className: 'mt-8' })}>
                Create your digital wardrobe
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
            <div className="group relative min-h-64 overflow-hidden lg:min-h-full" aria-hidden="true">
              <Image
                src="/wearmix-fashion-images/web/inspiration-office.jpg"
                alt=""
                fill
                sizes="(max-width: 1024px) 100vw, 560px"
                className="object-cover object-center transition-transform duration-700 group-hover:scale-[1.03]"
              />
              <div className="absolute inset-0 bg-gradient-to-r from-primary/40 to-transparent" />
            </div>
          </div>
        </section>
      </main>

      <MarketingFooter />

      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }} />
    </>
  );
}
