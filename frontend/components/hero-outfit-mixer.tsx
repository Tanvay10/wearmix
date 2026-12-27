'use client';

import { useCallback, useEffect, useRef, useState, type CSSProperties } from 'react';
import Image from 'next/image';
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react';

import { cn } from '@/lib/utils';

interface GarmentAsset {
  id: string;
  label: string;
  src: string;
  alt: string;
}

const WHITE_SHIRT: GarmentAsset = {
  id: 'white-shirt',
  label: 'White shirt',
  src: '/hero-mixer/white-shirt.jpg',
  alt: 'White button-down shirt',
};
const CREAM_SWEATER: GarmentAsset = {
  id: 'cream-sweater',
  label: 'Cream sweater',
  src: '/hero-mixer/cream-sweater.jpg',
  alt: 'Cream knit sweater',
};
const DENIM_JACKET: GarmentAsset = {
  id: 'denim-jacket',
  label: 'Denim jacket',
  src: '/hero-mixer/denim-jacket.jpg',
  alt: 'Blue denim jacket',
};
const BEIGE_TROUSERS: GarmentAsset = {
  id: 'beige-trousers',
  label: 'Beige trousers',
  src: '/hero-mixer/beige-trousers.jpg',
  alt: 'Beige pleated trousers',
};
const BLACK_TROUSERS: GarmentAsset = {
  id: 'black-trousers',
  label: 'Black trousers',
  src: '/hero-mixer/black-trousers.jpg',
  alt: 'Black tailored trousers',
};
const JEANS: GarmentAsset = {
  id: 'jeans',
  label: 'Jeans',
  src: '/hero-mixer/jeans.jpg',
  alt: 'Folded blue jeans',
};
const WHITE_SNEAKERS: GarmentAsset = {
  id: 'white-sneakers',
  label: 'White sneakers',
  src: '/hero-mixer/white-sneakers.jpg',
  alt: 'White sneakers',
};
const BLACK_BOOTS: GarmentAsset = {
  id: 'black-boots',
  label: 'Black boots',
  src: '/hero-mixer/black-boots.jpg',
  alt: 'Black leather boots',
};

interface Combination {
  top: GarmentAsset;
  bottom: GarmentAsset;
  shoes: GarmentAsset;
}

/** Curated sequence: each step keeps at least one garment and changes one or two. */
const COMBINATIONS: Combination[] = [
  { top: WHITE_SHIRT, bottom: BEIGE_TROUSERS, shoes: WHITE_SNEAKERS },
  { top: WHITE_SHIRT, bottom: BLACK_TROUSERS, shoes: WHITE_SNEAKERS },
  { top: CREAM_SWEATER, bottom: BLACK_TROUSERS, shoes: BLACK_BOOTS },
  { top: CREAM_SWEATER, bottom: JEANS, shoes: BLACK_BOOTS },
  { top: DENIM_JACKET, bottom: JEANS, shoes: WHITE_SNEAKERS },
];

type Slot = keyof Combination;

const HOLD_MS = 3500;

/**
 * One garment zone. The incoming garment slides/fades into the exact same
 * slot the outgoing one leaves (which fades out beneath it); unchanged
 * garments keep the same key and never re-animate.
 */
function SlotZone({
  asset,
  changed,
  className,
}: {
  asset: GarmentAsset;
  changed: boolean;
  className: string;
}) {
  const [rendered, setRendered] = useState(asset);
  const [exiting, setExiting] = useState<GarmentAsset | null>(null);

  useEffect(() => {
    if (asset.id === rendered.id) return;
    setExiting(rendered);
    setRendered(asset);
    const timer = window.setTimeout(() => setExiting(null), 550);
    return () => window.clearTimeout(timer);
  }, [asset, rendered]);

  return (
    <div className={`absolute ${className}`}>
      {exiting && (
        <Image
          src={exiting.src}
          alt=""
          fill
          sizes="(max-width: 640px) 60vw, 340px"
          className="object-contain drop-shadow-xl transition-all duration-500 -translate-x-4 scale-95 opacity-0"
          aria-hidden
        />
      )}
      <div
        key={asset.id}
        className={cn(
          'garment-piece h-full w-full',
          changed && '[filter:drop-shadow(0_0_20px_rgba(143,123,184,0.55))]',
        )}
        style={{ '--dx': '26px', '--dy': '14px' } as CSSProperties}
      >
        <Image
          src={asset.src}
          alt={asset.alt}
          fill
          sizes="(max-width: 640px) 60vw, 340px"
          className="object-contain drop-shadow-xl"
        />
      </div>
    </div>
  );
}

export function HeroOutfitMixer() {
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [inView, setInView] = useState(true);
  const [hoverPaused, setHoverPaused] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  const combo = COMBINATIONS[index];
  const previous = COMBINATIONS[(index - 1 + COMBINATIONS.length) % COMBINATIONS.length];
  const changedSlots = (Object.keys(combo) as Slot[]).filter((slot) => combo[slot].id !== previous[slot].id);
  const paused = !playing || !inView || hoverPaused;

  // Respect reduced motion: start paused, the user can press play manually.
  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      setPlaying(false);
    }
  }, []);

  // Pause while the hero is off-screen.
  useEffect(() => {
    const node = rootRef.current;
    if (!node) return;
    const observer = new IntersectionObserver(
      ([entry]) => setInView(entry.isIntersecting),
      { threshold: 0.2 },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (paused) return;
    const timer = window.setTimeout(() => {
      setIndex((current) => (current + 1) % COMBINATIONS.length);
    }, HOLD_MS);
    return () => window.clearTimeout(timer);
  }, [index, paused]);

  const goTo = useCallback((next: number) => {
    setIndex(((next % COMBINATIONS.length) + COMBINATIONS.length) % COMBINATIONS.length);
    setPlaying(false);
  }, []);

  return (
    <div
      ref={rootRef}
      className="animate-fade-up [animation-delay:120ms]"
      onMouseEnter={() => setHoverPaused(true)}
      onMouseLeave={() => setHoverPaused(false)}
      onFocus={() => setHoverPaused(true)}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setHoverPaused(false);
      }}
    >
      <div
        className="relative aspect-[4/5] overflow-hidden rounded-[2rem] border border-[#E5D9C9] shadow-xl sm:aspect-[4/3] lg:aspect-[5/6]"
        style={{
          background:
            'radial-gradient(circle at 82% 12%, #ECE5F5 0%, transparent 52%), radial-gradient(circle at 8% 92%, #F4E2D8 0%, transparent 48%), linear-gradient(180deg, #FCF9F4, #F4ECDF)',
        }}
        role="region"
        aria-label="Outfit combinations"
      >
        <div className="absolute left-1/2 top-[5%] h-[90%] w-[62%] -translate-x-1/2 rounded-t-full border border-[#E9DFCF] bg-white/35" aria-hidden="true" />

        <span
          key={index}
          className="combo-label absolute left-4 top-4 z-20 rounded-full bg-[#24211F]/85 px-3 py-1 text-xs font-medium text-white backdrop-blur"
          aria-hidden="true"
        >
          New combination
        </span>

        <SlotZone asset={combo.top} changed={changedSlots.includes('top')} className="left-[16%] top-[6%] h-[38%] w-[68%]" />
        <SlotZone asset={combo.bottom} changed={changedSlots.includes('bottom')} className="left-[22%] top-[45%] h-[35%] w-[56%]" />
        <SlotZone asset={combo.shoes} changed={changedSlots.includes('shoes')} className="bottom-[5%] left-[27%] h-[13%] w-[46%]" />
      </div>

      <p className="mt-3 text-center text-sm text-muted-foreground" aria-live="polite">
        {combo.top.label} · {combo.bottom.label} · {combo.shoes.label}
      </p>

      <div className="mt-3 flex items-center gap-3">
        <button
          type="button"
          onClick={() => goTo(index - 1)}
          aria-label="Previous combination"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border bg-card shadow-sm transition-all duration-300 hover:scale-105 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ChevronLeft className="h-5 w-5" aria-hidden="true" />
        </button>

        <div className="flex flex-1 items-center gap-1.5" role="tablist" aria-label="Outfit combinations">
          {COMBINATIONS.map((candidate, i) => (
            <button
              key={i}
              type="button"
              role="tab"
              aria-selected={i === index}
              aria-label={`Combination ${i + 1}: ${candidate.top.label} with ${candidate.bottom.label}`}
              onClick={() => goTo(i)}
              className="h-4 flex-1 overflow-hidden rounded-full bg-border/70 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {i === index ? (
                <span
                  key={index}
                  className="carousel-progress block h-full w-full origin-left rounded-full bg-primary"
                  style={{
                    animationDuration: `${HOLD_MS}ms`,
                    animationPlayState: paused ? 'paused' : 'running',
                  }}
                />
              ) : (
                <span className="block h-full w-full rounded-full transition-colors hover:bg-muted-foreground/40" />
              )}
            </button>
          ))}
        </div>

        <button
          type="button"
          onClick={() => goTo(index + 1)}
          aria-label="Next combination"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border bg-card shadow-sm transition-all duration-300 hover:scale-105 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ChevronRight className="h-5 w-5" aria-hidden="true" />
        </button>
        <button
          type="button"
          onClick={() => setPlaying((value) => !value)}
          aria-label={playing ? 'Pause animation' : 'Play animation'}
          aria-pressed={!playing}
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border bg-card shadow-sm transition-all duration-300 hover:scale-105 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {playing ? <Pause className="h-4 w-4" aria-hidden="true" /> : <Play className="h-4 w-4" aria-hidden="true" />}
        </button>
      </div>
    </div>
  );
}
