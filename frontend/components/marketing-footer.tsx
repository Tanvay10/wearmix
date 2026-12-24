import Link from 'next/link';

import { BrandLogo } from '@/components/brand-logo';
import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';

const PRODUCT_LINKS = [
  { href: '/#features', label: 'Features' },
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/features', label: 'Outfit ideas' },
  { href: '/signup', label: 'Get started' },
  { href: '/login', label: 'Sign in' },
];

// The most-searched outfit guides, linked from every public page.
const STYLE_GUIDE_SLUGS = [
  'date-outfit-ideas',
  'office-outfit-ideas',
  'mens-outfit-ideas',
  'womens-outfit-ideas',
  'wedding-guest-outfit-ideas',
  'pinterest-outfit-ideas',
];

const STYLE_GUIDE_LINKS = [
  { href: '/style-guides', label: 'All style guides' },
  ...STYLE_GUIDE_SLUGS.flatMap((slug) => {
    const page = FEATURE_PAGES.find((candidate) => candidate.slug === slug);
    return page ? [{ href: featurePath(page), label: page.navLabel }] : [];
  }),
];

const COMPANY_LINKS: { href: string; label: string; external?: boolean }[] = [
  { href: '/about', label: 'About WearMix' },
  { href: 'https://insidekode.in', label: 'InsideKode', external: true },
  { href: 'https://insidekode.in/contact', label: 'Contact', external: true },
];

const LEGAL_LINKS = [
  { href: '/privacy', label: 'Privacy Policy' },
  { href: '/terms', label: 'Terms & Conditions' },
];

/** Public marketing footer, shared by the landing, about and feature pages. */
export function MarketingFooter() {
  return (
    <footer className="border-t bg-secondary/30">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-2 lg:grid-cols-[1.4fr_1fr_1fr_1fr_1fr]">
          <div className="max-w-sm space-y-4">
            <BrandLogo className="h-7 w-auto" />
            <p className="text-sm text-muted-foreground">Your wardrobe. Your AI stylist.</p>
            <p className="text-sm leading-relaxed text-muted-foreground">
              WearMix turns the clothes you already own into a digital wardrobe with outfit ideas
              for every occasion.
            </p>
            <p className="text-sm text-muted-foreground">
              A product of{' '}
              <a
                href="https://insidekode.in"
                className="font-medium text-foreground underline-offset-4 hover:underline"
              >
                InsideKode
              </a>
              .
            </p>
          </div>

          <nav aria-label="Product" className="space-y-3 text-sm">
            <h2 className="eyebrow">Product</h2>
            <ul className="space-y-2">
              {PRODUCT_LINKS.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>

          <nav aria-label="Style guides" className="space-y-3 text-sm">
            <h2 className="eyebrow">Style guides</h2>
            <ul className="space-y-2">
              {STYLE_GUIDE_LINKS.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>

          <nav aria-label="Company" className="space-y-3 text-sm">
            <h2 className="eyebrow">Company</h2>
            <ul className="space-y-2">
              {COMPANY_LINKS.map((link) => (
                <li key={link.href}>
                  {link.external ? (
                    <a href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                      {link.label}
                    </a>
                  ) : (
                    <Link href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                      {link.label}
                    </Link>
                  )}
                </li>
              ))}
            </ul>
          </nav>

          <nav aria-label="Legal" className="space-y-3 text-sm">
            <h2 className="eyebrow">Legal</h2>
            <ul className="space-y-2">
              {LEGAL_LINKS.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>

        <div className="mt-10 flex flex-col gap-2 border-t pt-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} InsideKode. All rights reserved.</p>
          <p>Made for people who love what they wear.</p>
        </div>
      </div>
    </footer>
  );
}
