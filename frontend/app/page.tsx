import type { Metadata } from 'next';
import Image from 'next/image';
import Link from 'next/link';
import {
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CalendarDays,
  Camera,
  Check,
  Heart,
  Layers,
  Palette,
  Shirt,
  Sparkles,
  TrendingUp,
  Users,
  Wand2,
} from 'lucide-react';

import { BrandLogo } from '@/components/brand-logo';
import { MarketingFooter } from '@/components/marketing-footer';
import { MarketingHeader } from '@/components/marketing-header';
import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? 'https://wearmix.vercel.app';
const PAGE_TITLE = 'WearMix — AI Digital Wardrobe & Outfit Ideas';
const PAGE_DESCRIPTION =
  'WearMix is your AI-powered digital wardrobe and outfit planner. Digitize your closet, get outfit ideas for dates, the office, weddings and Pinterest-inspired looks from clothes you own, preview combinations and plan what to wear. Free to start.';

export const metadata: Metadata = {
  title: PAGE_TITLE,
  description: PAGE_DESCRIPTION,
  keywords: [
    'digital wardrobe',
    'digital wardrobe app',
    'AI wardrobe assistant',
    'ai outfit suggestions',
    'ai outfit generator',
    'closet organizer app',
    'virtual closet',
    'outfit ideas',
    'date outfit ideas',
    'what to wear on a date',
    'shirts for date for men',
    'first date outfit ideas',
    'pinterest outfit ideas',
    'recreate pinterest outfits',
    'office outfit ideas',
    'wedding guest outfit ideas',
    "men's outfit ideas",
    "women's outfit ideas",
    'outfit planner',
    'what to wear today',
    'weekly outfit planner',
    'virtual try on',
    'try before you buy outfit app',
    'outfit combination preview',
    'capsule wardrobe app',
    'wardrobe management',
  ],
  authors: [{ name: 'InsideKode', url: 'https://insidekode.in' }],
  creator: 'InsideKode',
  publisher: 'InsideKode',
  category: 'Lifestyle',
  alternates: { canonical: '/' },
  openGraph: {
    type: 'website',
    url: SITE_URL,
    siteName: 'WearMix',
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    images: [
      {
        url: '/marketing/og-home.png',
        width: 1200,
        height: 630,
        alt: 'WearMix — turn your wardrobe digital',
      },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: PAGE_TITLE,
    description: PAGE_DESCRIPTION,
    images: ['/marketing/og-home.png'],
  },
  robots: { index: true, follow: true },
};

const BENEFITS = [
  {
    icon: Camera,
    title: 'Digitize your closet',
    body: 'Snap a photo of each piece once. WearMix catalogues the category, colour, fabric and season, so everything you own becomes searchable in seconds.',
  },
  {
    icon: Sparkles,
    title: 'Outfits from clothes you own',
    body: 'Ask for a look for work, a wedding or a lazy Sunday and get suggestions built from your actual wardrobe — not a shopping cart.',
  },
  {
    icon: CalendarDays,
    title: 'Plan the week',
    body: 'Save looks to your outfit history and plan ahead, so mornings stop starting with an open closet and a blank stare.',
  },
  {
    icon: Wand2,
    title: 'Try before you buy',
    body: 'Mix pieces from your own wardrobe, preview the combination and see the full look before you commit to wearing it.',
  },
  {
    icon: Users,
    title: 'Share with family',
    body: 'Keep a family wardrobe, rate each other’s looks and let the whole household style itself from one shared closet.',
  },
  {
    icon: BarChart3,
    title: 'Learn what you actually wear',
    body: 'Wardrobe analytics show what earns its space, what never leaves the hanger and which purchases were a waste of money.',
  },
];

const USPS = [
  {
    icon: Sparkles,
    title: 'AI outfit ideas',
    body: 'Looks built from the clothes you already own.',
  },
  {
    icon: Camera,
    title: 'Your closet, digitized',
    body: 'Photograph once, find any piece in seconds.',
  },
  {
    icon: Wand2,
    title: 'Try before you buy',
    body: 'Preview combinations before you wear them.',
  },
  {
    icon: Check,
    title: 'Free to start',
    body: 'Create your wardrobe with no card needed.',
  },
];

const STEPS = [
  {
    title: 'Photograph your pieces',
    body: 'Add each garment with a quick photo. Tags, notes and colours are optional extras, not homework.',
  },
  {
    title: 'WearMix organizes your closet',
    body: 'AI reads each item, groups your wardrobe and pairs it with everything that goes together.',
  },
  {
    title: 'Get dressed with a plan',
    body: 'Pick a suggestion, preview it, save it for later or wear it today. Your closet finally works for you.',
  },
];

// Most-searched outfit guides, surfaced on the home page for internal linking.
const OCCASION_SLUGS = [
  'date-outfit-ideas',
  'pinterest-outfit-ideas',
  'ai-outfit-suggestions',
  'virtual-try-on',
  'office-outfit-ideas',
  'wedding-guest-outfit-ideas',
  'mens-outfit-ideas',
  'womens-outfit-ideas',
];

const OCCASION_PAGES = OCCASION_SLUGS.flatMap((slug) => {
  const page = FEATURE_PAGES.find((candidate) => candidate.slug === slug);
  return page ? [page] : [];
});

const FAQS = [
  {
    question: 'What exactly is WearMix?',
    answer:
      'WearMix is an AI-powered digital wardrobe and outfit planner. You photograph the clothes you own, and they become a searchable closet that suggests outfits, saves looks and helps you plan what to wear.',
  },
  {
    question: 'Is WearMix free?',
    answer:
      'You can create an account and start digitizing your wardrobe for free. AI features run on a free allowance, and inviting friends who join can earn more.',
  },
  {
    question: 'How does the AI know what goes together?',
    answer:
      'Each item is analysed for attributes such as category, colour and style, then matched against the rest of your wardrobe, your saved outfits and the occasion you ask for. You always make the final call.',
  },
  {
    question: 'Does WearMix work on my phone?',
    answer:
      'Yes. WearMix is a web app that works in your phone browser, so you can photograph items, browse outfits and plan looks on the go. It works on desktop too.',
  },
  {
    question: 'Who owns WearMix?',
    answer:
      'WearMix is a product of InsideKode (insidekode.in). You can reach the team through insidekode.in/contact.',
  },
  {
    question: 'Can WearMix help me choose a date outfit?',
    answer:
      'Yes. Tell WearMix you are looking for date outfit ideas — including a shirt for date night or a first-date look — and it will build combinations from your own wardrobe that you can preview before you get dressed.',
  },
  {
    question: 'Can I recreate Pinterest outfit ideas with my own clothes?',
    answer:
      'Yes. Use your saved Pinterest pins as inspiration for colours and silhouettes, then rebuild the look from pieces already in your digitized WearMix wardrobe and preview the combination.',
  },
  {
    question: 'What happens to my photos?',
    answer:
      'Your photos stay part of your wardrobe and are used to provide the features you ask for. The Privacy Policy explains exactly what is stored and how it is used.',
  },
];

const jsonLd = {
  '@context': 'https://schema.org',
  '@graph': [
    {
      '@type': 'Organization',
      name: 'InsideKode',
      url: 'https://insidekode.in',
      contactPoint: {
        '@type': 'ContactPoint',
        contactType: 'customer support',
        url: 'https://insidekode.in/contact',
      },
    },
    {
      '@type': 'WebSite',
      name: 'WearMix',
      url: SITE_URL,
      description: PAGE_DESCRIPTION,
    },
    {
      '@type': 'SoftwareApplication',
      name: 'WearMix',
      applicationCategory: 'LifestyleApplication',
      operatingSystem: 'Web',
      url: SITE_URL,
      description:
        'An AI-powered digital wardrobe and outfit planner that helps you organize your closet, get outfit suggestions and plan what to wear.',
      offers: {
        '@type': 'Offer',
        price: '0',
        priceCurrency: 'USD',
        description: 'Free to start with a free AI allowance.',
      },
      publisher: { '@type': 'Organization', name: 'InsideKode', url: 'https://insidekode.in' },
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

export default function Home() {
  return (
    <>
      <MarketingHeader />

      <main>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 pb-8 pt-12 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:pb-10 lg:pt-20">
            <div className="animate-fade-up">
              <p className="eyebrow mb-4 flex items-center gap-2">
                <Shirt className="h-4 w-4" aria-hidden="true" />
                Your AI wardrobe assistant
              </p>
              <h1 className="page-title max-w-xl text-4xl sm:text-5xl lg:text-6xl">
                Turn your wardrobe digital.
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground">
                WearMix turns the clothes you already own into a smart digital closet that gets you
                dressed every morning. Photograph your pieces, get outfits that actually fit your
                life, and never stare into a full closet with nothing to wear again.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="/login" className={buttonVariants({ size: 'lg' })}>
                  Turn your wardrobe digital
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
                <Link href="#how-it-works" className={buttonVariants({ variant: 'outline', size: 'lg' })}>
                  See how it works
                </Link>
              </div>
              <ul className="mt-7 flex flex-wrap gap-x-6 gap-y-2 text-sm text-muted-foreground">
                {['Free to start', 'Private by default', 'Phone and desktop'].map((item) => (
                  <li key={item} className="flex items-center gap-1.5">
                    <Check className="h-4 w-4 text-primary" aria-hidden="true" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            <div className="relative animate-fade-up [animation-delay:120ms]">
              <div className="group overflow-hidden rounded-[2rem] border bg-card shadow-xl">
                <Image
                  src="/marketing/hero-wardrobe.svg"
                  alt="An illustrated wardrobe with hanging clothes beside a phone showing a digital wardrobe grid"
                  width={1200}
                  height={900}
                  priority
                  className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
                />
              </div>
              <div className="absolute -bottom-5 left-5 hidden animate-float-soft items-center gap-2 rounded-full border bg-background px-4 py-2 text-sm font-medium shadow-sm sm:flex">
                <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
                1 closet, endless outfits
              </div>
            </div>
          </div>
        </section>

        {/* USP strip */}
        <section aria-label="Why WearMix" className="mx-auto max-w-6xl px-4 pb-8 sm:px-6">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {USPS.map((usp) => {
              const Icon = usp.icon;
              return (
                <div
                  key={usp.title}
                  className="group flex items-start gap-3 rounded-2xl border bg-card p-4 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <div>
                    <p className="text-sm font-semibold leading-snug">{usp.title}</p>
                    <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{usp.body}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* What is WearMix */}
        <section className="border-y bg-secondary/40" aria-labelledby="what-is-wearmix">
          <div className="mx-auto max-w-4xl px-4 py-10 text-center sm:px-6 sm:py-12">
            <p className="eyebrow">What is WearMix?</p>
            <h2 id="what-is-wearmix" className="page-title mt-3">
              A digital wardrobe that thinks with you.
            </h2>
            <p className="mt-5 text-lg leading-relaxed text-muted-foreground">
              WearMix is an AI-powered wardrobe app and outfit planner. It takes the clothes you
              already own and turns them into a digital closet you can search, style and share.
              Instead of guessing in front of the mirror, you get outfit ideas built from your real
              wardrobe, a history of what you wore, and a clear picture of what you actually use.
            </p>
          </div>
        </section>

        {/* Outfit ideas by occasion (SEO feature guides) */}
        <section
          className="mx-auto max-w-6xl scroll-mt-20 px-4 py-12 sm:px-6 lg:py-16"
          aria-labelledby="occasions-title"
        >
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow">Outfit ideas for every occasion</p>
            <h2 id="occasions-title" className="page-title mt-3">
              What are you getting dressed for?
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
              Searching for date outfit ideas, a shirt for date night, Pinterest outfit ideas to
              recreate, or office outfits that feel fresh? Pick an occasion — every guide builds
              the look from clothes you already own.
            </p>
          </div>

          <ul className="reveal-scroll mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {OCCASION_PAGES.map((page) => (
              <li key={page.slug}>
                <Link
                  href={featurePath(page)}
                  className="group flex h-full flex-col rounded-2xl border bg-card p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                >
                  <span className="flex items-start justify-between gap-3">
                    <span className="font-semibold leading-snug">{page.navLabel}</span>
                    <ArrowUpRight
                      className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-primary"
                      aria-hidden="true"
                    />
                  </span>
                  <span className="mt-2 text-sm leading-relaxed text-muted-foreground">{page.summary}</span>
                </Link>
              </li>
            ))}
            <li>
              <Link
                href="/features"
                className="group flex h-full flex-col justify-between gap-3 rounded-2xl bg-primary p-5 text-primary-foreground shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
              >
                <span className="flex items-start justify-between gap-3">
                  <span className="font-semibold leading-snug">All features &amp; outfit ideas</span>
                  <ArrowRight
                    className="mt-0.5 h-4 w-4 shrink-0 transition-transform duration-300 group-hover:translate-x-1"
                    aria-hidden="true"
                  />
                </span>
                <span className="text-sm leading-relaxed text-primary-foreground/90">
                  Digital wardrobe, outfit planner, office and wedding guest guides — everything in one place.
                </span>
              </Link>
            </li>
          </ul>
        </section>

        {/* Benefits */}
        <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="features-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow">How WearMix helps every day</p>
            <h2 id="features-title" className="page-title mt-3">
              Less decision fatigue. Better outfits.
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
              Your wardrobe should make getting dressed easier, not harder. WearMix handles the
              remembering, matching and planning so you can just put something on.
            </p>
          </div>

          <div className="reveal-scroll mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {BENEFITS.map((benefit) => {
              const Icon = benefit.icon;
              return (
                <article key={benefit.title} className="group rounded-2xl border bg-card p-6 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md">
                  <div className="mb-4 flex h-11 w-11 items-center justify-center rounded-xl bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110">
                    <Icon className="h-5 w-5" aria-hidden="true" />
                  </div>
                  <h3 className="text-lg font-semibold">{benefit.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{benefit.body}</p>
                </article>
              );
            })}
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="scroll-mt-20 border-y bg-secondary/40" aria-labelledby="how-it-works-title">
          <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
            <div className="reveal-scroll max-w-2xl">
              <p className="eyebrow">How it works</p>
              <h2 id="how-it-works-title" className="page-title mt-3">
                Three steps to a closet that works.
              </h2>
            </div>
            <ol className="reveal-scroll mt-10 grid gap-5 md:grid-cols-3">
              {STEPS.map((step, index) => (
                <li key={step.title} className="relative rounded-2xl border bg-card p-6 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md">
                  <span className="mb-4 flex h-10 w-10 items-center justify-center rounded-full bg-primary font-serif text-lg font-bold text-primary-foreground">
                    {index + 1}
                  </span>
                  <h3 className="text-lg font-semibold">{step.title}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Feature split: organized wardrobe */}
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24">
          <div className="order-2 lg:order-1">
            <p className="eyebrow">Your closet, organized</p>
            <h2 className="page-title mt-3">A wardrobe that knows what’s in it.</h2>
            <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
              Every shirt, jacket and pair of shoes gets its own place in your digital wardrobe.
              Filter by colour or category, rediscover forgotten pieces, and build outfits around
              what you already own instead of buying more.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-muted-foreground">
              {[
                'Automatic tags for category, colour, fabric and season',
                'Searchable closet that works like a good memory',
                'Saved outfits and pairing ideas you can reuse',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div className="group order-1 overflow-hidden rounded-[2rem] border bg-card shadow-lg lg:order-2">
            <Image
              src="/marketing/outfit-planning.svg"
              alt="A flat lay of a shirt, trousers, jacket, loafers, bag and watch arranged as a planned outfit"
              width={1200}
              height={900}
              className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
            />
          </div>
        </section>

        {/* Feature split: get ready */}
        <section className="border-y bg-secondary/40">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24">
            <div className="group overflow-hidden rounded-[2rem] border bg-card shadow-lg">
              <Image
                src="/marketing/get-ready.svg"
                alt="An illustrated mirror with someone trying on an outfit, flanked by two jackets"
                width={1200}
                height={900}
                className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
              />
            </div>
            <div>
              <p className="eyebrow">Mornings, sorted</p>
              <h2 className="page-title mt-3">From “nothing to wear” to out the door.</h2>
              <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
                Tell WearMix where you’re going and what the weather is doing, and it suggests looks
                from your own closet. Preview them, swap a piece, rate the result, and save the ones
                that work for next time.
              </p>
              <div className="mt-6 grid gap-4 sm:grid-cols-2">
                <div className="rounded-xl border bg-card p-4">
                  <Heart className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
                  <h3 className="font-semibold">Rate and learn</h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    The more you rate, the better your suggestions get.
                  </p>
                </div>
                <div className="rounded-xl border bg-card p-4">
                  <Palette className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
                  <h3 className="font-semibold">Colour confident</h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    See which colours and pairings actually work together.
                  </p>
                </div>
                <div className="rounded-xl border bg-card p-4">
                  <Layers className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
                  <h3 className="font-semibold">Layer smart</h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Build looks for the season, not just the moment.
                  </p>
                </div>
                <div className="rounded-xl border bg-card p-4">
                  <TrendingUp className="mb-2 h-5 w-5 text-primary" aria-hidden="true" />
                  <h3 className="font-semibold">Wear more, buy less</h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    Spot the gaps in your wardrobe before you shop.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Try before you buy */}
        <section
          className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24"
          aria-labelledby="try-on-title"
        >
          <div>
            <p className="eyebrow">Try before you buy</p>
            <h2 id="try-on-title" className="page-title mt-3">
              See the combination before you wear it.
            </h2>
            <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
              Build a look from pieces you already own. Combine tops, bottoms, layers and shoes
              from your wardrobe, preview them together, and swap items until the outfit clicks.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-muted-foreground">
              {[
                'Mix and match items from your own closet',
                'Preview complete combinations, not just single pieces',
                'Compare alternatives and keep the best look',
                'Save the winner to your outfit history',
              ].map((item) => (
                <li key={item} className="flex items-start gap-2">
                  <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
            <Link href="/login" className={buttonVariants({ size: 'default', className: 'mt-6' })}>
              Try it with your wardrobe
              <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
          <div className="group overflow-hidden rounded-[2rem] border bg-card shadow-lg">
            <Image
              src="/marketing/try-on.svg"
              alt="Wardrobe item cards for a shirt, trousers and shoes combining into a complete outfit preview"
              width={1200}
              height={900}
              className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
            />
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="faq-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow">FAQ</p>
            <h2 id="faq-title" className="page-title mt-3">
              Questions, answered.
            </h2>
          </div>
          <div className="mt-8 divide-y rounded-2xl border bg-card">
            {FAQS.map((faq) => (
              <details key={faq.question} className="group px-5 py-4">
                <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-semibold">
                  {faq.question}
                  <span className="text-xl leading-none text-muted-foreground transition-transform group-open:rotate-45" aria-hidden="true">
                    +
                  </span>
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{faq.answer}</p>
              </details>
            ))}
          </div>
        </section>

        {/* Final CTA */}
        <section className="mx-auto max-w-6xl px-4 pb-16 sm:px-6 lg:pb-24">
          <div className="rounded-[2rem] bg-primary px-6 py-14 text-center text-primary-foreground shadow-lg sm:px-10">
            <div className="mx-auto mb-6 flex w-fit justify-center rounded-2xl bg-background px-5 py-3 shadow-sm">
              <BrandLogo className="h-7 w-auto" />
            </div>
            <h2 className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              Your closet, but smarter.
            </h2>
            <p className="mx-auto mt-4 max-w-xl text-base leading-relaxed text-primary-foreground/90">
              Join WearMix and turn the wardrobe you already have into outfits you actually want to
              wear.
            </p>
            <div className="mt-8 flex flex-col justify-center gap-3 sm:flex-row">
              <Link href="/login" className={buttonVariants({ variant: 'secondary', size: 'lg' })}>
                Turn your wardrobe digital
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
              <Link
                href="/signup"
                className={buttonVariants({ variant: 'outline', size: 'lg', className: 'border-primary-foreground/40 bg-transparent text-primary-foreground hover:bg-primary-foreground/10 hover:text-primary-foreground' })}
              >
                Create a free account
              </Link>
            </div>
          </div>
        </section>
      </main>

      <MarketingFooter />

      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
    </>
  );
}
