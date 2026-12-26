'use client';

import { useState, type CSSProperties } from 'react';
import { Check, RotateCcw } from 'lucide-react';

type GarmentKind = 'shirt' | 'trousers' | 'shoes' | 'bag' | 'glasses' | 'watch';

function Garment({ kind, color, className }: { kind: GarmentKind; color: string; className?: string }) {
  switch (kind) {
    case 'trousers':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" fill={color} className={className}>
          <path d="M34 12h32l4 76H56L50 46l-6 42H30z" />
          <path d="M34 12h32v7H34z" fill="#00000026" />
        </svg>
      );
    case 'shoes':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" fill={color} className={className}>
          <path d="M6 66q0-16 16-16h10q12 0 16 12l4 8H6zM52 66q0-16 16-16h10q12 0 16 12l4 8H52z" />
          <path d="M6 70h46M52 70h46" stroke="#00000030" strokeWidth="4" strokeLinecap="round" />
        </svg>
      );
    case 'bag':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" fill={color} className={className}>
          <path d="M38 40q0-22 12-22t12 22" fill="none" stroke={color} strokeWidth="6" strokeLinecap="round" opacity="0.75" />
          <path d="M26 40h48l6 46H20z" />
          <path d="M50 52v16" stroke="#ffffff59" strokeWidth="3" strokeLinecap="round" />
        </svg>
      );
    case 'glasses':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" fill="none" stroke={color} strokeWidth="6" className={className}>
          <circle cx="30" cy="56" r="16" fill="#00000026" />
          <circle cx="70" cy="56" r="16" fill="#00000026" />
          <path d="M46 50q4-6 8 0M15 49 7 39M85 49l8-10" strokeLinecap="round" />
        </svg>
      );
    case 'watch':
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" className={className}>
          <rect x="40" y="4" width="20" height="92" rx="9" fill={color} opacity="0.55" />
          <circle cx="50" cy="50" r="25" fill="#FBF7F1" stroke={color} strokeWidth="6" />
          <path d="M50 50V37M50 50l11 7" stroke="#54483D" strokeWidth="4" strokeLinecap="round" />
        </svg>
      );
    case 'shirt':
    default:
      return (
        <svg viewBox="0 0 100 100" aria-hidden="true" fill={color} className={className}>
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
  floatDelay?: number;
}

function Piece({ kind, color, className, delay = 0, dx = '0px', dy = '18px', rot = 0, floatDelay = 0 }: PieceProps) {
  return (
    <div
      className={`garment-piece absolute ${className}`}
      style={{ '--delay': `${delay}s`, '--dx': dx, '--dy': dy, '--rot': `${rot}deg`, '--rot-end': '0deg' } as CSSProperties}
    >
      <div className="garment-float" style={{ '--float-delay': `${floatDelay}s` } as CSSProperties}>
        <Garment kind={kind} color={color} className="h-auto w-full drop-shadow-md" />
      </div>
    </div>
  );
}

/**
 * Interactive clothing assembly: shirt → trousers → shoes → accessories →
 * complete outfit. Remounting on replay restarts the staggered CSS sequence;
 * the global reduced-motion rule settles every piece instantly.
 */
export function ClothingShowcase() {
  const [cycle, setCycle] = useState(0);

  return (
    <div>
      <div
        className="on-light-surface relative aspect-[4/3] overflow-hidden rounded-[2rem] border border-[#E5D9C9] shadow-xl sm:aspect-[16/9]"
        style={{
          background:
            'radial-gradient(circle at 82% 12%, #ECE5F5 0%, transparent 52%), radial-gradient(circle at 8% 92%, #F4E2D8 0%, transparent 48%), linear-gradient(180deg, #FCF9F4, #F4ECDF)',
        }}
      >
        <div className="absolute left-1/2 top-[6%] h-[88%] w-[54%] -translate-x-1/2 rounded-t-full border border-[#E9DFCF] bg-white/35" aria-hidden="true" />

        <div key={cycle} className="absolute inset-0" aria-hidden="true">
          <Piece kind="shirt" color="#F6EFE4" className="left-[35%] top-[10%] w-[30%]" delay={0.15} dx="-36px" dy="-12px" />
          <Piece kind="trousers" color="#A9BBCB" className="left-[39%] top-[42%] w-[24%]" delay={0.7} dx="36px" dy="10px" />
          <Piece kind="shoes" color="#7A6B5E" className="bottom-[7%] left-[36%] w-[30%]" delay={1.2} dy="28px" />
          <Piece kind="glasses" color="#54483D" className="right-[13%] top-[16%] w-[17%]" delay={1.65} dx="26px" dy="-10px" rot={4} floatDelay={0.5} />
          <Piece kind="bag" color="#B9C4A8" className="right-[8%] top-[38%] w-[17%]" delay={1.85} dx="28px" dy="12px" rot={5} floatDelay={0.9} />
          <Piece kind="watch" color="#B08D57" className="left-[13%] top-[26%] w-[11%]" delay={2.05} dx="-24px" dy="10px" rot={-6} floatDelay={1.3} />
          <div className="absolute inset-x-0 bottom-[5%] flex justify-center">
            <div className="garment-piece" style={{ '--delay': '2.4s', '--dy': '14px' } as CSSProperties}>
              <div className="flex items-center gap-2 whitespace-nowrap rounded-full bg-[#24211F] px-4 py-2 text-sm font-semibold text-white shadow-lg">
                <Check className="h-4 w-4" aria-hidden="true" />
                Complete outfit — from your wardrobe
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
        <p className="text-sm text-muted-foreground">
          Shirt → trousers → shoes → accessories → complete outfit
        </p>
        <button
          type="button"
          onClick={() => setCycle((value) => value + 1)}
          className="inline-flex items-center gap-2 rounded-full border bg-card px-4 py-2 text-sm font-medium shadow-sm transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md"
        >
          <RotateCcw className="h-4 w-4" aria-hidden="true" />
          Replay animation
        </button>
      </div>
    </div>
  );
}
