'use client';

import { useRef } from 'react';
import Image from 'next/image';
import Link from 'next/link';
import { ArrowRight, ChevronLeft, ChevronRight } from 'lucide-react';

import { featurePath, getFeaturePage } from '@/lib/seo/feature-pages';

interface RailItem {
  slug: string;
  label: string;
  image: string;
  alt: string;
}

const ITEMS: RailItem[] = [
  {
    slug: 'date-outfit-ideas',
    label: 'Date night outfits',
    image: '/wearmix-fashion-images/web/date-night-outfit.jpg',
    alt: 'Date night outfit flat lay with a black satin blouse, tailored trousers, pointed heels and a handbag',
  },
  {
    slug: 'office-outfit-ideas',
    label: 'Office outfits',
    image: '/wearmix-fashion-images/web/inspiration-office.jpg',
    alt: 'Office outfit flat lay with a black blazer, white shirt, black trousers and loafers',
  },
  {
    slug: 'casual-outfit-ideas',
    label: 'Casual everyday outfits',
    image: '/wearmix-fashion-images/web/inspiration-casual.jpg',
    alt: 'Casual outfit flat lay with a cream knit sweater, blue jeans, white sneakers and a cap',
  },
  {
    slug: 'wedding-guest-outfit-ideas',
    label: 'Wedding guest outfits',
    image: '/wearmix-fashion-images/web/inspiration-wedding.jpg',
    alt: 'Wedding guest outfit with a blush embroidered drape, embellished clutch and ornate jewellery',
  },
  {
    slug: 'mens-outfit-ideas',
    label: "Men's outfit ideas",
    image: '/wearmix-fashion-images/web/inspiration-mens-casual.jpg',
    alt: 'Relaxed men’s outfit flat lay with a green shirt, beige trousers and white sneakers',
  },
  {
    slug: 'womens-outfit-ideas',
    label: "Women's outfit ideas",
    image: '/features/web/ai-outfit-suggestions.jpg',
    alt: 'Women’s neutral outfit flat lay with a cream knit sweater, beige trousers, sneakers and a brown handbag',
  },
  {
    slug: 'pinterest-outfit-ideas',
    label: 'Pinterest-inspired outfits',
    image: '/features/web/pinterest-outfit-ideas.jpg',
    alt: 'Moodboard of outfit inspiration photos with a denim jacket, striped shirt and pleated skirt',
  },
  {
    slug: 'outfit-planner',
    label: 'Seasonal outfit planning',
    image: '/features/web/outfit-planner.jpg',
    alt: 'Four planned outfits in panels for different seasons and occasions',
  },
];

/** Horizontal, snap-scrolling outfit inspiration rail linking to the SEO feature pages. */
export function InspirationRail() {
  const railRef = useRef<HTMLDivElement>(null);

  const scroll = (direction: 1 | -1) => {
    const rail = railRef.current;
    if (!rail) return;
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    rail.scrollBy({ left: direction * rail.clientWidth * 0.8, behavior: reduced ? 'auto' : 'smooth' });
  };

  return (
    <div>
      <div className="reveal-scroll flex flex-wrap items-end justify-between gap-6">
        <div className="max-w-2xl">
          <p className="eyebrow mb-4 flex items-center gap-3">
            <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
            Outfit inspiration
          </p>
          <h2 className="font-serif text-3xl font-semibold tracking-tight sm:text-4xl">
            Explore outfit ideas for every occasion.
          </h2>
          <p className="mt-4 text-lg leading-relaxed text-muted-foreground">
            Every rail below opens a full style guide — practical combinations built from pieces
            already in your closet.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => scroll(-1)}
            aria-label="Scroll outfit ideas left"
            className="flex h-11 w-11 items-center justify-center rounded-full border bg-card shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
          >
            <ChevronLeft className="h-5 w-5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => scroll(1)}
            aria-label="Scroll outfit ideas right"
            className="flex h-11 w-11 items-center justify-center rounded-full border bg-card shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
          >
            <ChevronRight className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div
        ref={railRef}
        className="scrollbar-none reveal-scroll -mx-4 mt-8 flex snap-x snap-mandatory gap-5 overflow-x-auto px-4 pb-2 sm:-mx-6 sm:px-6"
      >
        {ITEMS.flatMap((item) => {
          const page = getFeaturePage(item.slug);
          if (!page) return [];
          return (
            <Link
              key={item.slug}
              href={featurePath(page)}
              aria-label={`${item.label} — explore the guide`}
              className="group w-[240px] shrink-0 snap-start sm:w-[280px]"
            >
              <span className="relative block aspect-[4/5] overflow-hidden rounded-[1.75rem] border bg-card shadow-sm transition-all duration-300 group-hover:shadow-lg">
                <Image
                  src={item.image}
                  alt={item.alt}
                  fill
                  sizes="(max-width: 640px) 240px, 280px"
                  className="object-cover transition-transform duration-700 ease-out group-hover:scale-[1.04]"
                />
                <span className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/20 to-transparent" aria-hidden="true" />
              </span>
              <span className="mt-4 flex items-center justify-between gap-3">
                <span className="font-serif text-xl font-semibold leading-snug">{item.label}</span>
                <ArrowRight
                  className="h-4 w-4 shrink-0 text-muted-foreground transition-all duration-300 group-hover:translate-x-1 group-hover:text-primary"
                  aria-hidden="true"
                />
              </span>
              <span className="mt-1 block text-sm text-muted-foreground">Explore the guide</span>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
