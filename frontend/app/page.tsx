import type { Metadata } from 'next';
import { cookies } from 'next/headers';
import { redirect } from 'next/navigation';
import Image from 'next/image';
import Link from 'next/link';
import {
  ArrowRight,
  CalendarDays,
  Check,
  Layers,
  Shirt,
  Sparkles,
  Tag,
  Wand2,
  X,
} from 'lucide-react';

import { sessionCookie } from '@/lib/session-cookies';
import { InspirationRail } from '@/components/inspiration-rail';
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
    'casual outfit ideas',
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

const BEFORE_ITEMS = [
  'Cluttered closet',
  'Forgotten clothes',
  'Same old combinations',
  'Daily decision fatigue',
];

const AFTER_ITEMS = [
  'Organized wardrobe',
  'Discover new outfits',
  'More combinations',
  'Plan outfits ahead',
];

const STEPS: { title: string; body: string; image: string; imageAlt: string; options?: string[] }[] = [
  {
    title: 'Upload your clothes',
    body: 'Two easy ways to add a garment — pick whichever matches the photos you already have.',
    image: '/features/web/digital-wardrobe.jpg',
    imageAlt: 'A minimalist wardrobe rail with shirts, knitwear, blazers and dresses hanging ready to photograph',
    options: [
      'Bulk upload: upload many clothing photos at once — AI analyzes each photo, auto-tags the garment and saves it to your wardrobe.',
      'One by one: upload your clothes pic by pic, adding each garment individually.',
    ],
  },
  {
    title: 'Build your digital wardrobe',
    body: 'Organize your wardrobe by type, colour and style — each piece automatically tagged from its photo.',
    image: '/wearmix-fashion-images/web/digital-wardrobe-grid.jpg',
    imageAlt: 'Organized wardrobe flat lay with folded shirts, sweaters, jackets, trousers and shoes arranged by category',
  },
  {
    title: 'Discover your next outfit',
    body: 'Get AI-powered outfit suggestions using your wardrobe — previewed before you wear them.',
    image: '/features/web/ai-outfit-suggestions.jpg',
    imageAlt: 'A complete neutral outfit flat lay with a cream knit, beige trousers, sneakers and a handbag',
  },
];

const WHY_BENEFITS = [
  'Make better use of existing clothes',
  'Discover forgotten wardrobe pieces',
  'Create new outfit combinations',
  'Reduce outfit decision fatigue',
  'Plan your outfits ahead',
  'Understand your personal wardrobe',
];

const FAQS = [
  {
    question: 'What is a digital wardrobe?',
    answer:
      'A digital wardrobe is a searchable copy of your real closet: every garment has a photo, category, colours and tags, so you can browse, search and combine your clothes on screen instead of pulling everything out physically.',
  },
  {
    question: 'What is WearMix?',
    answer:
      'WearMix is an AI-powered digital wardrobe and outfit planner by InsideKode. You photograph the clothes you own, and WearMix organizes them into a digital closet that suggests outfits, previews combinations and tracks what you wear.',
  },
  {
    question: 'How does an AI outfit planner work?',
    answer:
      'Each item you photograph is analysed for attributes such as category, colour and style. When you ask for a look — for the office, a date, a wedding — WearMix matches pieces from your own wardrobe that work together and lets you preview, swap and save the combination.',
  },
  {
    question: 'Can I upload my existing clothes?',
    answer:
      'Yes — there are two ways in the Add Item dialog. Bulk upload: select many clothing photos at once and AI analyzes and auto-tags each garment for you, saving it straight to your wardrobe (you can edit details later). Single item: add garments one by one, each with its own photo.',
  },
  {
    question: 'Can WearMix suggest outfits using clothes I own?',
    answer:
      'Yes — that is the point. Suggestions are built from your digitized wardrobe rather than shopping listings, so every idea is wearable today without buying anything new.',
  },
  {
    question: 'Is WearMix free to use?',
    answer:
      'You can create an account and start digitizing your wardrobe for free. AI features run on a free allowance, and inviting friends who join can earn additional uses.',
  },
  {
    question: 'Does WearMix work on mobile?',
    answer:
      'Yes. WearMix is a web app that works in your phone browser, so you can photograph items, browse outfits and plan looks on the go. It works on desktop too.',
  },
  {
    question: 'What happens to my uploaded clothing photos?',
    answer:
      'Your photos become part of your private wardrobe and are used to provide the features you request. Photos submitted for AI analysis are processed to return your results, and the Privacy Policy explains exactly what is stored and how it is used.',
  },
  {
    question: 'How does digital wardrobe organization work?',
    answer:
      'WearMix groups your pieces automatically by category, colour, fabric and season as you add photos. You can filter and search by any of those attributes, save combinations as outfits, and review analytics to see what you actually wear.',
  },
  {
    question: 'Who owns WearMix?',
    answer:
      'WearMix is a product of InsideKode (insidekode.in). You can reach the team through insidekode.in/contact.',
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
      publisher: { '@type': 'Organization', name: 'InsideKode', url: 'https://insidekode.in' },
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

export default async function Home() {
  // Installed PWAs start at '/' (see app/manifest.ts). Signed-in users go
  // straight to the dashboard; logged-out visitors see the landing page.
  // Presence of the session cookie is enough — the dashboard layout's auth
  // check remains the authority and sends invalid sessions to /login.
  const { name } = sessionCookie();
  const cookieStore = await cookies();
  if (cookieStore.get(name) || cookieStore.get(`${name}.0`)) {
    redirect('/dashboard');
  }

  return (
    <>
      <MarketingHeader />

      <main>
        {/* Hero */}
        <section className="relative overflow-hidden">
          <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 pb-14 pt-12 sm:px-6 lg:grid-cols-2 lg:pb-20 lg:pt-20">
            <div className="min-w-0 animate-fade-up">
              <p className="eyebrow mb-5 flex items-center gap-3">
                <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                AI digital wardrobe
              </p>
              <h1 className="font-serif text-5xl font-semibold leading-[1.02] tracking-tight sm:text-6xl">
                Your wardrobe.{' '}
                <em className="italic text-primary">Reimagined.</em>
              </h1>
              <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground">
                Turn the clothes you already own into a digital wardrobe. Discover new
                combinations, plan your outfits and find something to wear without buying
                something new.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="/signup" className={buttonVariants({ size: 'lg' })}>
                  Build my digital wardrobe
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
                <Link href="#how-it-works" className={buttonVariants({ variant: 'outline', size: 'lg' })}>
                  See how it works
                </Link>
              </div>
              <ul className="mt-7 space-y-2 text-sm text-muted-foreground">
                {[
                  'AI-powered outfit suggestions',
                  'Your own clothes, organized',
                  'Free to get started',
                ].map((item) => (
                  <li key={item} className="flex items-center gap-1.5">
                    <Check className="h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                    {item}
                  </li>
                ))}
              </ul>
            </div>

            <div className="relative animate-fade-up [animation-delay:120ms]">
              <div className="relative aspect-[4/3] overflow-hidden rounded-[2rem] border bg-card shadow-xl lg:aspect-[4/5] xl:aspect-[4/3]">
                <Image
                  src="/wearmix-fashion-images/web/homepage-hero.jpg"
                  alt="Neutral clothing flat lay with a cream sweater, white shirt, denim jacket, beige trousers, sneakers, a handbag, sunglasses and a watch"
                  fill
                  priority
                  sizes="(max-width: 1024px) 100vw, 620px"
                  className="carousel-image object-cover object-right"
                />
              </div>

              <div className="absolute -left-3 bottom-10 hidden w-40 -rotate-3 sm:block lg:-left-8" aria-hidden="true">
                <div className="garment-float overflow-hidden rounded-2xl border bg-white p-2 shadow-xl">
                  <Image
                    src="/wearmix-fashion-images/web/date-night-outfit.jpg"
                    alt=""
                    width={320}
                    height={180}
                    className="h-auto w-full rounded-lg object-cover"
                  />
                  <p className="px-1 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">Date night, from your closet</p>
                </div>
              </div>

              <div className="absolute -right-2 top-8 hidden w-36 rotate-3 sm:block lg:-right-5" aria-hidden="true">
                <div className="garment-float overflow-hidden rounded-2xl border bg-white p-2 shadow-xl" style={{ animationDelay: '0.8s' }}>
                  <Image
                    src="/wearmix-fashion-images/web/digital-wardrobe-grid.jpg"
                    alt=""
                    width={320}
                    height={180}
                    className="h-auto w-full rounded-lg object-cover"
                  />
                  <p className="px-1 pb-1 pt-2 text-[11px] font-medium text-muted-foreground">Every piece, organized</p>
                </div>
              </div>

              <div className="absolute -bottom-5 right-6 hidden animate-float-soft items-center gap-2 rounded-full border bg-background px-4 py-2 text-sm font-medium shadow-md sm:flex">
                <Sparkles className="h-4 w-4 text-primary" aria-hidden="true" />
                AI outfit suggestions
              </div>
            </div>
          </div>
        </section>

        {/* Problem / solution */}
        <section className="px-4 sm:px-6" aria-labelledby="problem-title">
          <div className="mx-auto max-w-7xl rounded-[2rem] bg-secondary px-5 py-14 sm:px-8 lg:py-16">
            <div className="reveal-scroll max-w-2xl">
              <p className="eyebrow mb-4 flex items-center gap-3">
                <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                The problem
              </p>
              <h2 id="problem-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                Full closet. Nothing to wear?
              </h2>
              <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
                You have great clothes, but it&apos;s hard to see new ways to style them.
              </p>
            </div>

            <div className="reveal-scroll mt-10 grid gap-5 md:grid-cols-2">
              <div className="rounded-[1.75rem] border bg-card/70 p-6 shadow-sm sm:p-8">
                <h3 className="eyebrow">Before</h3>
                <ul className="mt-5 space-y-4 text-base text-muted-foreground">
                  {BEFORE_ITEMS.map((item) => (
                    <li key={item} className="flex items-start gap-3">
                      <X className="mt-1 h-4 w-4 shrink-0 text-muted-foreground/70" aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="rounded-[1.75rem] border border-primary/25 bg-accent/50 p-6 shadow-sm sm:p-8">
                <h3 className="eyebrow text-accent-foreground">After — with WearMix</h3>
                <ul className="mt-5 space-y-4 text-base text-foreground">
                  {AFTER_ITEMS.map((item) => (
                    <li key={item} className="flex items-start gap-3">
                      <Check className="mt-1 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="mx-auto max-w-7xl scroll-mt-20 px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="how-title">
          <div className="reveal-scroll max-w-2xl">
            <p className="eyebrow mb-4 flex items-center gap-3">
              <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
              How WearMix works
            </p>
            <h2 id="how-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
              From your closet to new outfits in 3 simple steps.
            </h2>
          </div>

          <ol className="reveal-scroll relative mt-10 grid gap-5 md:grid-cols-3">
            <span aria-hidden="true" className="absolute left-[calc(33.333%-22px)] top-1/2 z-10 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full border bg-background shadow-md lg:flex">
              <ArrowRight className="h-4 w-4 text-primary" />
            </span>
            <span aria-hidden="true" className="absolute left-[calc(66.666%-22px)] top-1/2 z-10 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full border bg-background shadow-md lg:flex">
              <ArrowRight className="h-4 w-4 text-primary" />
            </span>
            {STEPS.map((step, index) => (
              <li
                key={step.title}
                className="group rounded-[1.75rem] border bg-card p-4 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md sm:p-5"
              >
                <div className="relative mb-6 aspect-[16/10] overflow-hidden rounded-2xl">
                  <Image
                    src={step.image}
                    alt={step.imageAlt}
                    fill
                    sizes="(max-width: 768px) 100vw, 400px"
                    className="object-cover transition-transform duration-700 ease-out group-hover:scale-105"
                  />
                </div>
                <p className="font-serif text-5xl font-semibold text-primary/25 transition-colors duration-300 group-hover:text-primary/50" aria-hidden="true">
                  {String(index + 1).padStart(2, '0')}
                </p>
                <h3 className="mt-4 text-xl font-semibold">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{step.body}</p>
                {step.options && (
                  <ul className="mt-4 space-y-2.5 border-t pt-4">
                    {step.options.map((option) => (
                      <li key={option} className="flex items-start gap-2 text-sm leading-relaxed text-muted-foreground">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-primary" aria-hidden="true" />
                        <span>
                          <strong className="font-semibold text-foreground">{option.split(':')[0]}:</strong>
                          {option.slice(option.indexOf(':') + 1)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ol>

          <div className="mt-10">
            <Link href="/signup" className={buttonVariants({ size: 'lg' })}>
              Build my digital wardrobe
              <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </section>

        {/* AI features showcase */}
        <section id="features" className="scroll-mt-20 bg-[#F0E8F5] dark:bg-accent" aria-labelledby="features-title">
          <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24">
            <div className="grid gap-10 lg:grid-cols-[0.85fr_1.15fr] lg:gap-14">
              <div className="reveal-scroll self-start lg:sticky lg:top-24">
                <p className="eyebrow mb-4 flex items-center gap-3">
                  <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                  Powered by AI
                </p>
                <h2 id="features-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                  Everything you need for a smarter wardrobe.
                </h2>
                <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
                  Smart tools to organize, style and plan your outfits — all in one place.
                </p>
                <Link href="/features" className={buttonVariants({ size: 'lg', className: 'mt-8' })}>
                  Explore all features
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
              </div>
              <div className="reveal-scroll grid gap-4 sm:grid-cols-2">

                {[
                  {
                    icon: Shirt,
                    title: 'Digital wardrobe',
                    body: 'Keep all your clothes in one organized space.',
                    href: '/features/digital-wardrobe',
                  },
                  {
                    icon: Sparkles,
                    title: 'AI outfit suggestions',
                    body: 'Get new looks from the clothes you own.',
                    href: '/features/ai-outfit-suggestions',
                  },
                  {
                    icon: CalendarDays,
                    title: 'Outfit planner',
                    body: 'Plan your looks for the week, trips or events.',
                    href: '/features/outfit-planner',
                  },
                  {
                    icon: Wand2,
                    title: 'Virtual try-on',
                    body: 'Preview and mix outfits before you wear them.',
                    href: '/features/virtual-try-on',
                  },
                  {
                    icon: Tag,
                    title: 'Clothing categorization',
                    body: 'Automatically detect and organize your wardrobe.',
                    href: '/features/digital-wardrobe',
                  },
                  {
                    icon: Layers,
                    title: 'Wardrobe organization',
                    body: 'Sort by type, colour, season and more.',
                    href: '/features/digital-wardrobe',
                  },
                ].map((feature) => {
                  const Icon = feature.icon;
                  return (
                    <Link
                      key={feature.title}
                      href={feature.href}
                      className="group rounded-[1.5rem] border bg-card p-5 shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-md"
                    >
                      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-accent text-accent-foreground transition-transform duration-300 group-hover:scale-110">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <h3 className="font-semibold leading-snug">{feature.title}</h3>
                      <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{feature.body}</p>
                    </Link>
                  );
                })}

              </div>
            </div>
          </div>
        </section>

        {/* Outfit inspiration rail */}
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24" aria-label="Outfit inspiration">
          <InspirationRail />
        </section>

        {/* Digital wardrobe showcase */}
        <section className="border-y bg-secondary/40" aria-labelledby="showcase-title">
          <div className="mx-auto grid max-w-7xl items-center gap-10 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:py-24">
            <div className="group reveal-scroll overflow-hidden rounded-[2rem] border bg-card shadow-lg">
              <Image
                src="/features/web/virtual-try-on.jpg"
                alt="Individual wardrobe essentials arranged on a white background: cream knit, white shirt, denim jacket, beige trousers, sneakers, handbag and sunglasses"
                width={1400}
                height={788}
                className="h-auto w-full transition-transform duration-700 group-hover:scale-[1.02]"
              />
            </div>
            <div className="reveal-scroll">
              <p className="eyebrow mb-4 flex items-center gap-3">
                <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                Digital wardrobe showcase
              </p>
              <h2 id="showcase-title" className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
                Every piece, findable. Every combination, previewable.
              </h2>
              <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
                Individual garments become a real digital wardrobe: browse by category, filter by
                colour, and pull any piece into an outfit combination in seconds.
              </p>
              <ul className="mt-6 flex flex-wrap gap-2" aria-label="Wardrobe categories">
                {['Shirts & blouses', 'Knitwear', 'Jackets & blazers', 'Trousers', 'Dresses', 'Shoes', 'Bags & accessories'].map((category) => (
                  <li key={category} className="rounded-full border bg-card px-3.5 py-1.5 text-sm font-medium shadow-sm">
                    {category}
                  </li>
                ))}
              </ul>
              <p className="mt-6 flex items-center gap-2 text-sm text-muted-foreground">
                <span className="flex -space-x-1.5" aria-hidden="true">
                  <span className="h-5 w-5 rounded-full border-2 border-background bg-[#F1E8DB]" />
                  <span className="h-5 w-5 rounded-full border-2 border-background bg-[#A9BBCB]" />
                  <span className="h-5 w-5 rounded-full border-2 border-background bg-[#8F7BB8]" />
                  <span className="h-5 w-5 rounded-full border-2 border-background bg-[#54483D]" />
                </span>
                Grouped automatically by colour, category and season.
              </p>
              <Link href="/signup" className={buttonVariants({ size: 'lg', className: 'mt-8' })}>
                Organize my closet
                <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          </div>
        </section>

        {/* Why WearMix */}
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:py-24" aria-labelledby="why-title">
          <div className="grid items-center gap-12 lg:grid-cols-2">
            <div className="reveal-scroll relative pb-8">
              <div className="relative aspect-[4/5] overflow-hidden rounded-[2rem] border shadow-lg sm:aspect-[5/4] lg:aspect-[4/5]">
                <Image
                  src="/wearmix-fashion-images/web/homepage-hero.jpg"
                  alt="Close-up flat lay of a cream sweater, white shirt, denim jacket, beige trousers, sneakers, a handbag and sunglasses"
                  fill
                  sizes="(max-width: 1024px) 100vw, 600px"
                  className="object-cover object-[68%_center]"
                />
              </div>
              <p className="absolute bottom-1 left-6 -rotate-2 rounded-full bg-white/90 px-4 py-2 font-serif text-lg italic shadow-md">
                More looks from the same clothes.
              </p>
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
            </div>
          </div>
        </section>

        {/* FAQ */}
        <section className="mx-auto max-w-4xl px-4 pb-16 sm:px-6 lg:pb-24" aria-labelledby="faq-title">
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
                Your clothes. A hundred new possibilities.
              </h2>
              <p className="mt-4 max-w-md leading-relaxed text-primary-foreground/90">
                Give your wardrobe a smarter way to work. Create your free digital wardrobe and
                get your first outfit ideas from clothes you already own.
              </p>
              <div className="mt-8 flex flex-col gap-3 sm:flex-row">
                <Link href="/signup" className={buttonVariants({ variant: 'secondary', size: 'lg' })}>
                  Create your free wardrobe
                  <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                </Link>
                <Link
                  href="/login"
                  className={buttonVariants({ variant: 'outline', size: 'lg', className: 'border-primary-foreground/40 bg-transparent text-primary-foreground hover:bg-primary-foreground/10 hover:text-primary-foreground' })}
                >
                  Sign in
                </Link>
              </div>
            </div>
            <div className="group relative min-h-64 overflow-hidden lg:min-h-full" aria-hidden="true">
              <Image
                src="/features/web/date-outfit-ideas.jpg"
                alt=""
                fill
                sizes="(max-width: 1024px) 100vw, 560px"
                className="object-cover transition-transform duration-700 group-hover:scale-[1.03]"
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
