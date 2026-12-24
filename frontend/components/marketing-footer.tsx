import Link from 'next/link';

import { BrandLogo } from '@/components/brand-logo';
import { FEATURE_PAGES, featurePath } from '@/lib/seo/feature-pages';

const PRODUCT_LINKS = [
  { href: '/#how-it-works', label: 'How it works' },
  { href: '/features', label: 'All features & outfit ideas' },
  { href: '/about', label: 'About WearMix' },
  { href: '/login', label: 'Sign in' },
  { href: '/signup', label: 'Create an account' },
];

// The most-searched outfit guides, linked from every public page.
const OUTFIT_IDEA_SLUGS = [
  'date-outfit-ideas',
  'pinterest-outfit-ideas',
  'ai-outfit-suggestions',
  'office-outfit-ideas',
  'mens-outfit-ideas',
  'womens-outfit-ideas',
];

const OUTFIT_IDEA_LINKS = OUTFIT_IDEA_SLUGS.flatMap((slug) => {
  const page = FEATURE_PAGES.find((candidate) => candidate.slug === slug);
  return page ? [{ href: featurePath(page), label: page.navLabel }] : [];
});

const LEGAL_LINKS = [
  { href: '/privacy', label: 'Privacy Policy' },
  { href: '/terms', label: 'Terms & Conditions' },
  { href: 'https://insidekode.in/contact', label: 'Contact InsideKode', external: true },
];

/** Public marketing footer, shared by the landing and about pages. */
export function MarketingFooter() {
  return (
    <footer className="border-t bg-secondary/30">
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6">
        <div className="grid gap-10 md:grid-cols-2 lg:grid-cols-[1.5fr_1fr_1fr_1fr]">
          <div className="max-w-sm space-y-4">
            <BrandLogo className="h-7 w-auto" />
            <p className="text-sm leading-relaxed text-muted-foreground">
              WearMix is your AI-powered digital wardrobe: photograph your clothes, organize your
              closet, and get outfits you actually want to wear.
            </p>
            <p className="text-sm text-muted-foreground">
              WearMix is a product of{' '}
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

          <nav aria-label="Outfit ideas" className="space-y-3 text-sm">
            <h2 className="eyebrow">Outfit ideas</h2>
            <ul className="space-y-2">
              {OUTFIT_IDEA_LINKS.map((link) => (
                <li key={link.href}>
                  <Link href={link.href} className="text-muted-foreground transition-colors hover:text-foreground">
                    {link.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>

          <nav aria-label="Legal and contact" className="space-y-3 text-sm">
            <h2 className="eyebrow">Legal &amp; contact</h2>
            <ul className="space-y-2">
              {LEGAL_LINKS.map((link) => (
                <li key={link.href}>
                  {link.external ? (
                    <a
                      href={link.href}
                      className="text-muted-foreground transition-colors hover:text-foreground"
                    >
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
        </div>

        <div className="mt-10 flex flex-col gap-2 border-t pt-6 text-sm text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} InsideKode. All rights reserved.</p>
          <p>Made for people who love what they wear.</p>
        </div>
      </div>
    </footer>
  );
}
