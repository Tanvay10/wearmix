import Link from 'next/link';

import { BrandLogo } from '@/components/brand-logo';
import { buttonVariants } from '@/components/ui/button';

const NAV_LINKS = [
  { href: '/features', label: 'Outfit ideas' },
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/about', label: 'About' },
];

/** Public marketing header used on the landing, about and legal pages. */
export function MarketingHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border/70 bg-background/90 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <Link href="/" aria-label="WearMix home" className="flex shrink-0 items-center">
          <BrandLogo className="h-7 w-auto" />
        </Link>

        <nav aria-label="Main" className="hidden items-center gap-7 text-sm font-medium text-muted-foreground md:flex">
          {NAV_LINKS.map((link) => (
            <Link key={link.href} href={link.href} className="transition-colors hover:text-foreground">
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-1.5 sm:gap-2">
          <Link href="/login" className={buttonVariants({ variant: 'ghost', size: 'sm' })}>
            Sign in
          </Link>
          <Link href="/signup" className={buttonVariants({ size: 'sm' })}>
            Get started
          </Link>
        </div>
      </div>
    </header>
  );
}
