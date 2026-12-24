'use client';

import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react';
import Link from 'next/link';
import Image from 'next/image';
import { ArrowRight, Check, ChevronLeft, ChevronRight, Heart, Sparkles } from 'lucide-react';

import { buttonVariants } from '@/components/ui/button';
import { FEATURE_PAGES, featurePath, getFeaturePage, type FeaturePage } from '@/lib/seo/feature-pages';

/** The nine showcase slides, in runway order. */
const SLIDE_SLUGS = [
  'ai-outfit-suggestions',
  'date-outfit-ideas',
  'pinterest-outfit-ideas',
  'digital-wardrobe',
  'virtual-try-on',
  'outfit-planner',
  'office-outfit-ideas',
  'wedding-guest-outfit-ideas',
  'mens-outfit-ideas',
];

const SLIDES: FeaturePage[] = SLIDE_SLUGS.flatMap((slug) => {
  const page = getFeaturePage(slug);
  return page ? [page] : [];
});

/** Optimized copies of the photography in public/features (originals kept alongside). */
const SLIDE_IMAGES: Record<string, { src: string; alt: string; position?: string }> = {
  'ai-outfit-suggestions': {
    src: '/features/web/ai-outfit-suggestions.jpg',
    alt: 'Flat lay of a cream knit sweater, beige tailored trousers, white sneakers and a brown handbag arranged as a complete outfit',
  },
  'date-outfit-ideas': {
    src: '/features/web/date-outfit-ideas.jpg',
    alt: 'Elegant black satin evening outfit flat lay with pointed heels, a quilted clutch and gold jewellery',
  },
  'pinterest-outfit-ideas': {
    src: '/features/web/pinterest-outfit-ideas.jpg',
    alt: 'Moodboard of outfit inspiration photos: denim jacket, striped shirt, pleated skirt, sneakers and a shoulder bag',
  },
  'digital-wardrobe': {
    src: '/features/web/digital-wardrobe.jpg',
    alt: 'A minimalist wardrobe rail with shirts, knitwear, blazers and dresses neatly organized with shoes below',
  },
  'virtual-try-on': {
    src: '/features/web/virtual-try-on.jpg',
    alt: 'Individual wardrobe essentials on a white background: knit sweater, white shirt, denim jacket, trousers, sneakers, bag and watch',
  },
  'outfit-planner': {
    src: '/features/web/outfit-planner.jpg',
    alt: 'Four planned outfits in a style board: casual hoodie, office blazer look, lilac evening dress and a relaxed shirt outfit',
  },
  'office-outfit-ideas': {
    src: '/features/web/office-outfit-ideas.jpg',
    alt: 'Smart office outfit flat lay with a camel blazer, white shirt, dark trousers and leather loafers',
    position: 'center',
  },
  'wedding-guest-outfit-ideas': {
    src: '/features/web/wedding-guest-outfit-ideas.jpg',
    alt: 'Elegant wedding guest outfit flat lay with a black satin blouse, pointed heels and a quilted clutch',
    position: 'center',
  },
  'mens-outfit-ideas': {
    src: '/features/web/mens-outfit-ideas.jpg',
    alt: 'Upscale menswear flat lay with a camel blazer, white shirt, dark trousers, loafers, belt and watch',
  },
};

const AUTOPLAY_MS = 6000;

type GarmentKind = 'shirt' | 'trousers' | 'jacket' | 'dress' | 'knit' | 'shoes' | 'bag';

function Garment({ kind, color, className }: { kind: GarmentKind; color: string; className?: string }) {
  const common = { fill: color, className };
  switch (kind) {
    case 'trousers':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M34 12h32l4 76H56L50 46l-6 42H30z" />
          <path d="M34 12h32v7H34z" fill="#00000026" />
        </svg>
      );
    case 'jacket':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M34 12 14 34l12 15 8-8v47h32V41l8 8 12-15-20-22-16 16z" />
          <path d="M44 28l6 14 6-14M50 42v46" stroke="#ffffff59" strokeWidth="3" fill="none" strokeLinecap="round" />
        </svg>
      );
    case 'dress':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M40 8h20l-5 26 17 52H28l17-52z" />
          <path d="M42 36h16v6H42z" fill="#ffffff40" />
          <path d="M44 12q6 6 12 0" stroke="#00000026" strokeWidth="3" fill="none" strokeLinecap="round" />
        </svg>
      );
    case 'knit':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M35 13 14 30l11 48 11-4v12h28V74l11 4 11-48-21-17q-7 9-15 9t-15-9z" />
          <path d="M38 20q12 8 24 0" stroke="#00000026" strokeWidth="3" fill="none" strokeLinecap="round" />
        </svg>
      );
    case 'shoes':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M6 66q0-16 16-16h10q12 0 16 12l4 8H6zM52 66q0-16 16-16h10q12 0 16 12l4 8H52z" />
          <path d="M6 70h46M52 70h46" stroke="#00000030" strokeWidth="4" strokeLinecap="round" />
        </svg>
      );
    case 'bag':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M38 40q0-22 12-22t12 22" fill="none" stroke={color} strokeWidth="6" strokeLinecap="round" opacity="0.75" />
          <path d="M26 40h48l6 46H20z" />
          <path d="M50 52v16" stroke="#ffffff59" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );
    case 'shirt':
    default:
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" {...common}>
          <path d="M32 15 11 34l13 15 9-9v45h34V40l9 9 13-15-21-19-11 10q-7 5-14 0z" />
          <path d="M43 25q7 7 14 0" stroke="#00000026" strokeWidth="3" fill="none" strokeLinecap="round" />
          <path d="M50 32v51" stroke="#00000014" strokeWidth="3" strokeDasharray="5 5" />
        </svg>
      );
  }
}

interface PieceProps {
  kind: GarmentKind;
  color: string;
  className: string;
  delay?: number;
  dx?: string;
  dy?: string;
  rot?: number;
  rotEnd?: number;
  floatDelay?: number;
}

/** A clothing piece that slides/fades into place, then floats very gently. */
function Piece({ kind, color, className, delay = 0, dx = '0px', dy = '18px', rot = 0, rotEnd = 0, floatDelay = 0 }: PieceProps) {
  return (
    <div
      className={`garment-piece absolute ${className}`}
      style={{ '--delay': `${delay}s`, '--dx': dx, '--dy': dy, '--rot': `${rot}deg`, '--rot-end': `${rotEnd}deg` } as CSSProperties}
    >
      <div className="garment-float" style={{ '--float-delay': `${floatDelay}s` } as CSSProperties}>
        <Garment kind={kind} color={color} className="h-auto w-full drop-shadow-sm" />
      </div>
    </div>
  );
}

function Sparkle({ className, delay = 0 }: { className: string; delay?: number }) {
  return (
    <svg
      viewBox="0 0 100 100"
      aria-hidden="true"
      className={`animate-sparkle absolute ${className}`}
      style={{ animationDelay: `${delay}s` }}
    >
      <path d="M50 0l10 40 40 10-40 10-10 40-10-40L0 50l40-10z" fill="currentColor" />
    </svg>
  );
}

/** Animated outfit composition per feature. Mounted only while its slide is active, so entrances replay on every visit to the slide. */
function FashionVisual({ slug }: { slug: string }) {
  switch (slug) {
    case 'date-outfit-ideas':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <Piece kind="dress" color="#8F7BB8" className="left-[30%] top-[10%] w-[38%]" delay={0.1} dx="-34px" dy="-8px" rot={-4} />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[10%] left-[34%] w-[36%]" delay={0.55} dy="28px" />
          <Piece kind="bag" color="#D9A08C" className="right-[8%] top-[38%] w-[20%]" delay={0.8} dx="30px" rot={5} rotEnd={3} floatDelay={0.6} />
          <div className="garment-piece absolute right-[16%] top-[14%]" style={{ '--delay': '1s', '--dy': '-16px' } as CSSProperties}>
            <div className="garment-float flex h-11 w-11 items-center justify-center rounded-full bg-[#EBC9C1] text-[#A34A38] shadow-md">
              <Heart className="h-5 w-5" fill="currentColor" />
            </div>
          </div>
          <Sparkle className="left-[12%] top-[16%] h-6 w-6 text-[#C4B0E0]" delay={0.4} />
        </div>
      );

    case 'pinterest-outfit-ideas': {
      const cards = [
        { kind: 'dress' as GarmentKind, color: '#C4B0E0', className: 'left-[4%] top-[8%] w-[38%]', rot: -8, delay: 0.05 },
        { kind: 'shirt' as GarmentKind, color: '#BFCDB5', className: 'right-[4%] top-[10%] w-[38%]', rot: 7, delay: 0.3 },
        { kind: 'bag' as GarmentKind, color: '#D9A08C', className: 'bottom-[8%] left-[14%] w-[36%]', rot: 5, delay: 0.55 },
        { kind: 'shoes' as GarmentKind, color: '#A9BBCB', className: 'bottom-[12%] right-[8%] w-[40%]', rot: -6, delay: 0.8 },
      ];
      return (
        <div className="absolute inset-0" aria-hidden="true">
          {cards.map((card) => (
            <div
              key={card.kind + card.delay}
              className={`garment-piece absolute ${card.className}`}
              style={{ '--delay': `${card.delay}s`, '--dx': '0px', '--dy': '26px', '--rot': `${card.rot - 7}deg`, '--rot-end': `${card.rot}deg` } as CSSProperties}
            >
              <div className="garment-float rounded-2xl bg-white/95 p-3 shadow-lg" style={{ '--float-delay': `${card.delay + 0.4}s` } as CSSProperties}>
                <Garment kind={card.kind} color={card.color} className="h-auto w-full" />
                <div className="mt-2 h-1.5 w-2/3 rounded-full bg-[#E9DFD1]" />
                <div className="mt-1.5 h-1.5 w-1/2 rounded-full bg-[#F1E8DB]" />
              </div>
            </div>
          ))}
          <div className="garment-piece absolute" style={{ '--delay': '1.05s', '--dy': '10px', left: 'calc(50% - 24px)', top: 'calc(50% - 24px)' } as CSSProperties}>
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-[#C62828] font-serif text-xl font-bold text-white shadow-lg">P</div>
          </div>
        </div>
      );
    }

    case 'digital-wardrobe':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <div className="absolute left-[8%] right-[8%] top-[20%] h-1.5 rounded-full bg-[#8A7C6E]" />
          <Piece kind="shirt" color="#BFCDB5" className="left-[10%] top-[24%] w-[26%]" delay={0.1} dy="-18px" />
          <Piece kind="jacket" color="#8F7BB8" className="left-[38%] top-[24%] w-[26%]" delay={0.35} dy="-18px" />
          <Piece kind="dress" color="#D9A08C" className="right-[10%] top-[24%] w-[26%]" delay={0.6} dy="-18px" />
          <Piece kind="trousers" color="#A9BBCB" className="bottom-[6%] left-[12%] w-[24%]" delay={0.85} dy="22px" />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[8%] right-[12%] w-[34%]" delay={1.05} dy="22px" />
          <div className="garment-piece absolute left-[8%] right-[8%] top-[68%] h-2 rounded-full bg-[#D8C9B6]" style={{ '--delay': '0.7s', '--dy': '12px' } as CSSProperties} />
        </div>
      );

    case 'virtual-try-on':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <Piece kind="shirt" color="#BFCDB5" className="left-[4%] top-[8%] w-[24%]" delay={0.05} dx="-26px" />
          <Piece kind="trousers" color="#A9BBCB" className="left-[6%] top-[38%] w-[20%]" delay={0.25} dx="-26px" />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[8%] left-[4%] w-[26%]" delay={0.45} dx="-26px" />
          <div className="garment-piece absolute left-[32%]" style={{ '--delay': '0.55s', '--dx': '-10px', top: 'calc(50% - 20px)' } as CSSProperties}>
            <div className="flex h-10 w-10 items-center justify-center rounded-full bg-primary text-primary-foreground shadow-md">
              <ArrowRight className="h-5 w-5" />
            </div>
          </div>
          <Piece kind="shirt" color="#BFCDB5" className="left-[46%] top-[12%] w-[34%]" delay={0.7} dx="30px" dy="-10px" />
          <Piece kind="trousers" color="#A9BBCB" className="left-[50%] top-[42%] w-[28%]" delay={0.95} dx="30px" />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[6%] left-[48%] w-[32%]" delay={1.2} dx="24px" dy="20px" />
        </div>
      );

    case 'outfit-planner': {
      const cells: { kind?: GarmentKind; color?: string }[] = [
        {}, { kind: 'shirt', color: '#BFCDB5' }, {}, { kind: 'dress', color: '#C4B0E0' }, {}, { kind: 'knit', color: '#D9A08C' }, {},
        { kind: 'trousers', color: '#A9BBCB' }, {}, { kind: 'jacket', color: '#8F7BB8' }, {}, {}, { kind: 'shirt', color: '#E9D9C6' }, {},
      ];
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <div
            className="garment-piece absolute left-[12%] top-[10%] w-[76%] rounded-2xl bg-white/95 p-4 shadow-xl"
            style={{ '--delay': '0.1s', '--dy': '22px' } as CSSProperties}
          >
            <div className="mb-3 flex items-center justify-between">
              <div className="h-2 w-16 rounded-full bg-[#D8CCBD]" />
              <div className="flex gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#D9A08C]" />
                <span className="h-2 w-2 rounded-full bg-[#BFCDB5]" />
                <span className="h-2 w-2 rounded-full bg-[#C4B0E0]" />
              </div>
            </div>
            <div className="grid grid-cols-7 gap-1.5">
              {cells.map((cell, i) => (
                <div key={i} className="flex aspect-square items-center justify-center rounded-lg bg-[#FAF5EC]">
                  {cell.kind && (
                    <div className="garment-piece w-4/5" style={{ '--delay': `${0.35 + i * 0.07}s`, '--dy': '10px' } as CSSProperties}>
                      <Garment kind={cell.kind} color={cell.color ?? '#8F7BB8'} className="h-auto w-full" />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
          <Piece kind="bag" color="#D9A08C" className="bottom-[6%] left-[6%] w-[18%]" delay={1.1} dx="-20px" dy="16px" floatDelay={0.8} />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[8%] right-[6%] w-[26%]" delay={1.25} dx="20px" dy="16px" floatDelay={1.1} />
        </div>
      );
    }

    case 'office-outfit-ideas':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <Piece kind="jacket" color="#54483D" className="left-[34%] top-[6%] w-[34%]" delay={0.1} dy="-24px" />
          <Piece kind="shirt" color="#F6EFE4" className="left-[40%] top-[16%] w-[22%]" delay={0.35} dy="-16px" />
          <Piece kind="trousers" color="#8A7C6E" className="left-[37%] top-[44%] w-[28%]" delay={0.6} dy="20px" />
          <Piece kind="shoes" color="#332C26" className="bottom-[6%] left-[36%] w-[32%]" delay={0.85} dy="24px" />
          <Piece kind="bag" color="#B08D57" className="right-[10%] top-[46%] w-[18%]" delay={1.05} dx="24px" rot={4} rotEnd={2} floatDelay={0.7} />
        </div>
      );

    case 'wedding-guest-outfit-ideas':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <Piece kind="dress" color="#C4B0E0" className="left-[32%] top-[8%] w-[36%]" delay={0.15} dy="-14px" />
          <Piece kind="jacket" color="#BFCDB5" className="right-[8%] top-[24%] w-[24%]" delay={0.55} dx="26px" rot={5} rotEnd={2} floatDelay={0.6} />
          <Piece kind="shoes" color="#B08D57" className="bottom-[8%] left-[34%] w-[34%]" delay={0.9} dy="22px" />
          <Sparkle className="left-[16%] top-[14%] h-5 w-5 text-[#B08D57]" delay={0.3} />
          <Sparkle className="right-[18%] top-[10%] h-7 w-7 text-[#C4B0E0]" delay={0.9} />
          <Sparkle className="left-[22%] bottom-[20%] h-4 w-4 text-[#D9A08C]" delay={1.3} />
        </div>
      );

    case 'mens-outfit-ideas':
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <div className="mens-look-a absolute inset-0">
            <Piece kind="shirt" color="#A9BBCB" className="left-[32%] top-[8%] w-[36%]" delay={0.1} dy="-18px" />
            <Piece kind="trousers" color="#54483D" className="left-[36%] top-[42%] w-[28%]" delay={0.4} dy="18px" />
            <Piece kind="shoes" color="#332C26" className="bottom-[6%] left-[34%] w-[34%]" delay={0.7} dy="20px" />
          </div>
          <div className="mens-look-b absolute inset-0 opacity-0">
            <Piece kind="jacket" color="#8F7BB8" className="left-[32%] top-[8%] w-[36%]" delay={0.1} dy="-18px" />
            <Piece kind="knit" color="#E9D9C6" className="left-[39%] top-[30%] w-[24%]" delay={0.4} dy="14px" />
            <Piece kind="trousers" color="#BFCDB5" className="left-[36%] top-[52%] w-[28%]" delay={0.65} dy="18px" />
            <Piece kind="shoes" color="#7A6B5E" className="bottom-[4%] left-[34%] w-[34%]" delay={0.9} dy="20px" />
          </div>
        </div>
      );

    case 'ai-outfit-suggestions':
    default:
      return (
        <div className="absolute inset-0" aria-hidden="true">
          <Piece kind="shirt" color="#F6EFE4" className="left-[31%] top-[10%] w-[38%]" delay={0.1} dx="-30px" dy="-10px" />
          <Piece kind="trousers" color="#A9BBCB" className="left-[35%] top-[46%] w-[30%]" delay={0.4} dx="28px" dy="8px" />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[7%] left-[33%] w-[36%]" delay={0.7} dy="26px" />
          <Piece kind="bag" color="#D9A08C" className="right-[7%] top-[40%] w-[19%]" delay={0.95} dx="28px" rot={6} rotEnd={3} floatDelay={0.8} />
          <div className="garment-piece absolute right-[10%] top-[12%]" style={{ '--delay': '1.15s', '--dy': '-14px' } as CSSProperties}>
            <div className="garment-float flex items-center gap-1.5 rounded-full bg-primary px-3.5 py-1.5 text-xs font-semibold text-primary-foreground shadow-lg">
              <Sparkles className="h-3.5 w-3.5" />
              AI styled
            </div>
          </div>
          <Sparkle className="left-[12%] top-[18%] h-6 w-6 text-[#C4B0E0]" delay={0.5} />
          <Sparkle className="left-[18%] bottom-[16%] h-4 w-4 text-[#D9A08C]" delay={1.1} />
        </div>
      );
  }
}

export function OutfitCarousel() {
  const [active, setActive] = useState(0);
  const [paused, setPaused] = useState(false);
  const [autoplayEnabled, setAutoplayEnabled] = useState(false);
  const touchStart = useRef<{ x: number; y: number } | null>(null);

  const count = SLIDES.length;

  const goTo = useCallback(
    (index: number) => {
      setActive(((index % count) + count) % count);
    },
    [count],
  );
  const next = useCallback(() => goTo(active + 1), [active, goTo]);
  const prev = useCallback(() => goTo(active - 1), [active, goTo]);

  // Autoplay only on larger, fine-pointer screens and when motion is welcome.
  useEffect(() => {
    const wide = window.matchMedia('(min-width: 768px)');
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    const update = () => setAutoplayEnabled(wide.matches && !reduced.matches);
    update();
    wide.addEventListener('change', update);
    reduced.addEventListener('change', update);
    return () => {
      wide.removeEventListener('change', update);
      reduced.removeEventListener('change', update);
    };
  }, []);

  useEffect(() => {
    if (!autoplayEnabled || paused) return;
    const id = setTimeout(() => goTo(active + 1), AUTOPLAY_MS);
    return () => clearTimeout(id);
  }, [active, paused, autoplayEnabled, goTo]);

  const handleKeyDown = (event: React.KeyboardEvent) => {
    if (event.key === 'ArrowRight') {
      event.preventDefault();
      next();
    } else if (event.key === 'ArrowLeft') {
      event.preventDefault();
      prev();
    } else if (event.key === 'Home') {
      event.preventDefault();
      goTo(0);
    } else if (event.key === 'End') {
      event.preventDefault();
      goTo(count - 1);
    }
  };

  const handleTouchStart = (event: React.TouchEvent) => {
    const touch = event.touches[0];
    if (touch) touchStart.current = { x: touch.clientX, y: touch.clientY };
  };

  const handleTouchEnd = (event: React.TouchEvent) => {
    const start = touchStart.current;
    touchStart.current = null;
    if (!start) return;
    const touch = event.changedTouches[0];
    if (!touch) return;
    const dx = touch.clientX - start.x;
    const dy = touch.clientY - start.y;
    if (Math.abs(dx) < 48 || Math.abs(dx) < Math.abs(dy)) return;
    if (dx < 0) next();
    else prev();
  };

  const current = SLIDES[active];

  return (
    <section
      aria-roledescription="carousel"
      aria-label="WearMix outfit ideas showcase"
      tabIndex={0}
      onKeyDown={handleKeyDown}
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      className="relative rounded-[2rem] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-4"
    >
      {/* Progress + counter */}
      <div className="mb-4 flex items-center gap-4">
        <p className="font-serif text-sm font-semibold tracking-wide text-muted-foreground" aria-hidden="true">
          {String(active + 1).padStart(2, '0')} <span className="text-border">/</span> {String(count).padStart(2, '0')}
        </p>
        <div className="h-[3px] flex-1 overflow-hidden rounded-full bg-border" aria-hidden="true">
          {autoplayEnabled ? (
            <div
              key={`${active}-${paused ? 'paused' : 'running'}`}
              className="carousel-progress h-full w-full origin-left bg-primary"
              style={{ animationPlayState: paused ? 'paused' : 'running' }}
            />
          ) : (
            <div className="h-full w-full bg-primary/40" />
          )}
        </div>
        <p className="hidden text-xs font-medium uppercase tracking-[0.16em] text-muted-foreground sm:block">
          {FEATURE_PAGES.length} style guides
        </p>
      </div>

      {/* Slides */}
      <div
        className="relative h-[680px] overflow-hidden rounded-[2rem] border bg-card shadow-xl sm:h-[640px] lg:h-[560px]"
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
      >
        {SLIDES.map((page, index) => {
          const isActive = index === active;
          const flipped = index % 2 === 1;
          const slideImage = SLIDE_IMAGES[page.slug];
          return (
            <article
              key={page.slug}
              role="group"
              aria-roledescription="slide"
              aria-label={`${index + 1} of ${count}: ${page.navLabel}`}
              aria-hidden={!isActive}
              className={`on-light-surface absolute inset-0 transition-all duration-700 ease-out ${
                isActive ? 'translate-x-0 scale-100 opacity-100' : 'pointer-events-none translate-x-8 scale-[0.99] opacity-0'
              }`}
            >
              <div
                className="absolute inset-0"
                aria-hidden="true"
                style={{
                  background:
                    'radial-gradient(circle at 82% 12%, #ECE5F5 0%, transparent 52%), radial-gradient(circle at 8% 92%, #F4E2D8 0%, transparent 48%), linear-gradient(180deg, #FCF9F4, #F4ECDF)',
                }}
              />
              <div className="relative grid h-full gap-5 p-5 pt-12 sm:p-8 lg:grid-cols-2 lg:gap-10 lg:p-10 lg:pt-10">
                <div className={`flex flex-col justify-center ${flipped ? 'lg:order-2' : ''}`}>
                  <p className="eyebrow text-slide-eyebrow mb-4 flex items-center gap-3">
                    <span className="inline-block h-px w-8 bg-primary" aria-hidden="true" />
                    {page.eyebrow} · {String(index + 1).padStart(2, '0')}
                  </p>
                  <h2 className="text-slide-ink font-serif text-3xl font-semibold leading-[1.05] tracking-tight sm:text-4xl xl:text-5xl">
                    {page.h1}
                  </h2>
                  <p className="mt-4 max-w-md text-base leading-relaxed text-slide-body sm:text-lg">{page.summary}</p>
                  <p className="mt-3 hidden max-w-md text-sm leading-relaxed text-slide-muted sm:block">
                    {page.intro[0]}
                  </p>
                  <div className="mt-6 flex flex-wrap items-center gap-4">
                    <Link
                      href={featurePath(page)}
                      tabIndex={isActive ? undefined : -1}
                      className={buttonVariants({ size: 'lg' })}
                      aria-label={`Explore feature: ${page.navLabel}`}
                    >
                      Explore feature
                      <ArrowRight className="ml-2 h-4 w-4" aria-hidden="true" />
                    </Link>
                    <span className="flex items-center gap-1.5 text-sm font-medium text-slide-muted">
                      <Check className="h-4 w-4 text-primary" aria-hidden="true" />
                      From clothes you own
                    </span>
                  </div>
                </div>

                <div
                  className={`relative overflow-hidden rounded-[1.75rem] border border-[#E5D9C9] ${flipped ? 'lg:order-1' : ''}`}
                  aria-hidden="true"
                >
                  {!slideImage && (
                    <>
                      <div className="absolute left-1/2 top-[7%] h-[88%] w-[56%] -translate-x-1/2 rounded-t-full border border-[#E9DFCF] bg-white/35" />
                      <div className="absolute -right-10 -top-10 h-40 w-40 rounded-full bg-[#ECE5F5]/70" />
                      <div className="absolute -bottom-12 -left-10 h-36 w-36 rounded-full bg-[#F4E2D8]/70" />
                    </>
                  )}
                  {slideImage ? (
                    isActive && (
                      <div className="absolute inset-0">
                        <Image
                          src={slideImage.src}
                          alt={slideImage.alt}
                          fill
                          sizes="(max-width: 1023px) 100vw, 640px"
                          priority={index === 0}
                          className="carousel-image object-cover"
                          style={slideImage.position ? { objectPosition: slideImage.position } : undefined}
                        />
                        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/15 to-transparent" />
                      </div>
                    )
                  ) : (
                    isActive && <FashionVisual slug={page.slug} />
                  )}
                </div>
              </div>
            </article>
          );
        })}

        {/* Prev / next arrows */}
        <button
          type="button"
          onClick={prev}
          aria-label="Previous slide"
          className="absolute left-3 top-1/2 z-20 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full on-light-surface slide-control border shadow-md transition-all duration-300 hover:scale-105 hover:bg-white active:translate-y-[-48%] sm:left-4"
        >
          <ChevronLeft className="h-5 w-5" aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={next}
          aria-label="Next slide"
          className="absolute right-3 top-1/2 z-20 flex h-11 w-11 -translate-y-1/2 items-center justify-center rounded-full on-light-surface slide-control border shadow-md transition-all duration-300 hover:scale-105 hover:bg-white active:translate-y-[-48%] sm:right-4"
        >
          <ChevronRight className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      {/* Pagination */}
      <div className="mt-5 flex items-center justify-center gap-2" aria-label="Choose slide">
        {SLIDES.map((page, index) => {
          const isActive = index === active;
          return (
            <button
              key={page.slug}
              type="button"
              aria-label={`Go to slide ${index + 1}: ${page.navLabel}`}
              aria-current={isActive || undefined}
              onClick={() => goTo(index)}
              className={`h-2.5 rounded-full transition-all duration-300 ${
                isActive ? 'w-9 bg-primary' : 'w-2.5 bg-border hover:bg-muted-foreground/50'
              }`}
            />
          );
        })}
      </div>

      <p aria-live="polite" className="sr-only">
        Showing slide {active + 1} of {count}: {current?.navLabel}
      </p>
    </section>
  );
}
