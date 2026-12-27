'use client';

import { useState } from 'react';
import Link from 'next/link';
import { Menu, X } from 'lucide-react';

import { BrandLogo } from '@/components/brand-logo';
import { buttonVariants } from '@/components/ui/button';

const NAV_LINKS = [
  { href: '/features', label: 'Outfit ideas' },
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/#features', label: 'Features' },
  { href: '/style-guides', label: 'Style Guides' },
  { href: '/about', label: 'About' },
];

/** Public marketing header used on the landing, about, features and legal pages. */
export function MarketingHeader() {
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/90 backdrop-blur-md">
      <div className="relative mx-auto grid h-16 max-w-7xl grid-cols-[auto_1fr_auto] items-center gap-4 px-4 sm:px-6">
        <Link href="/" aria-label="WearMix home" className="flex shrink-0 items-center" onClick={close}>
          <BrandLogo className="h-7 w-auto" />
        </Link>

        <nav aria-label="Main" className="hidden items-center justify-center gap-8 text-sm font-medium text-muted-foreground lg:flex">
          {NAV_LINKS.map((link) => (
            <Link key={link.href} href={link.href} className="transition-colors hover:text-foreground">
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-1.5 justify-self-end sm:gap-2">
          <Link href="/login" className={buttonVariants({ variant: 'ghost', size: 'sm' })}>
            Sign in
          </Link>
          <Link href="/signup" className={buttonVariants({ size: 'sm', className: 'hidden sm:inline-flex' })}>
            Get started
          </Link>
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            aria-label={open ? 'Close menu' : 'Open menu'}
            className="flex h-10 w-10 items-center justify-center rounded-md text-foreground transition-colors hover:bg-accent lg:hidden"
          >
            {open ? <X className="h-5 w-5" aria-hidden="true" /> : <Menu className="h-5 w-5" aria-hidden="true" />}
          </button>
        </div>

        {open && (
          <nav
            id="mobile-nav"
            aria-label="Mobile"
            className="absolute inset-x-0 top-full border-b bg-background px-4 py-4 shadow-lg lg:hidden"
          >
            <ul className="space-y-1 text-base">
              {NAV_LINKS.map((link) => (
                <li key={link.href}>
                  <Link
                    href={link.href}
                    onClick={close}
                    className="flex items-center justify-between rounded-lg px-3 py-2.5 font-medium transition-colors hover:bg-accent hover:text-accent-foreground"
                  >
                    {link.label}
                  </Link>
                </li>
              ))}
              <li className="flex gap-2 px-3 pb-1 pt-3">
                <Link href="/login" onClick={close} className={buttonVariants({ variant: 'outline', className: 'flex-1' })}>
                  Sign in
                </Link>
                <Link href="/signup" onClick={close} className={buttonVariants({ className: 'flex-1' })}>
                  Get started
                </Link>
              </li>
            </ul>
          </nav>
        )}
      </div>
    </header>
  );
}
