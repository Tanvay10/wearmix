import type { Metadata } from 'next';
import Link from 'next/link';

import { BrandLogo } from '@/components/brand-logo';

export const metadata: Metadata = {
  title: 'Terms & Conditions — Wearmix',
  description: 'The terms governing your use of Wearmix.',
  alternates: { canonical: '/terms' },
};

const SECTIONS: { heading: string; paragraphs: string[]; bullets?: string[] }[] = [
  {
    heading: '1. Acceptance of these terms',
    paragraphs: [
      'By creating an account or using Wearmix, you agree to these Terms & Conditions and our Privacy Policy. If you do not agree, please do not use the service.',
      'Wearmix is a personal wardrobe and outfit-planning service. Features may change over time, and additional terms may apply to specific features (which will be shown where those features are offered).',
    ],
  },
  {
    heading: '2. Your account',
    paragraphs: [
      'You must register with a valid email address and verify it before using AI features. You are responsible for keeping your password confidential and for all activity under your account.',
      'You must be old enough to form a binding contract in your country, and the information you provide must be accurate. One person may not use referrals or multiple accounts to abuse free allowances.',
    ],
  },
  {
    heading: '3. AI features, quotas and referrals',
    paragraphs: [
      'Wearmix uses artificial intelligence to analyse garment photos, suggest outfits and generate previews. AI output is approximate: colours, patterns and styling suggestions may be inaccurate, and generated previews are illustrations — not guarantees of fit, size, fabric behaviour or appearance.',
    ],
    bullets: [
      'New accounts receive a limited number of free AI uses.',
      'Inviting friends who sign up and verify their email can grant additional AI uses.',
      'We may change allowances, rates or availability at any time.',
      'AI features may be unavailable when usage limits, budgets or providers are exhausted.',
    ],
  },
  {
    heading: '4. Your photos and content',
    paragraphs: [
      'You own the photos and content you upload. By uploading them, you grant Wearmix a non-exclusive licence to store and process them solely to provide the features you request (analysis, wardrobe display, previews, and sharing features you explicitly use).',
      'Only upload photos you have the right to use — for example, do not upload photographs of other people without their consent. You are responsible for the content you add to your wardrobe.',
    ],
  },
  {
    heading: '5. Advertising',
    paragraphs: [
      'Wearmix may display advertisements, including full-screen interstitial ads shown while AI processing is running and ads served by Google (such as Google AdSense or Google Ad Manager). Ads are non-rewarded: watching or completing an ad is never required to receive your results, and no purchase or reward is tied to viewing ads.',
      'Advertisers are third parties; we do not endorse their products or services, and their own terms and privacy policies may apply when you interact with an ad.',
    ],
  },
  {
    heading: '6. Acceptable use',
    paragraphs: ['You agree not to:'],
    bullets: [
      'Use the service for any unlawful purpose or in violation of these terms;',
      'Upload illegal, infringing, or non-consensual imagery;',
      'Attempt to disrupt, overload, reverse-engineer (except where law permits), or gain unauthorised access to the service;',
      'Use automated means to abuse free allowances, referrals or rate limits;',
      'Misrepresent yourself or mislead other users.',
    ],
  },
  {
    heading: '7. Availability and changes',
    paragraphs: [
      'The service is provided on an “as available” basis. We may modify, suspend or discontinue features (including AI features and quotas) at any time. We may update these terms from time to time; continued use after changes take effect constitutes acceptance of the updated terms.',
    ],
  },
  {
    heading: '8. Liability',
    paragraphs: [
      'To the maximum extent permitted by law, Wearmix is not liable for indirect, incidental or consequential damages arising from use of the service, and AI-generated content is provided without warranties of accuracy, completeness or fitness for a particular purpose — including any purchase decision you make based on a preview.',
    ],
  },
  {
    heading: '9. Contact',
    paragraphs: [
      'WearMix is operated by InsideKode. Questions about these terms can be raised through the contact options inside the Wearmix app or at insidekode.in/contact.',
    ],
  },
];

export default function TermsPage() {
  return (
    <main className="mx-auto w-full max-w-3xl space-y-8 px-4 py-10 sm:px-6">
      <header className="space-y-4">
        <Link href="/" aria-label="Wearmix home" className="inline-block">
          <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[220px]" />
        </Link>
        <h1 className="text-3xl font-bold tracking-tight">Terms &amp; Conditions</h1>
        <p className="text-sm text-muted-foreground">Last updated: December 2026</p>
      </header>

      <div className="space-y-8">
        {SECTIONS.map((section) => (
          <section key={section.heading} className="space-y-3">
            <h2 className="text-lg font-semibold">{section.heading}</h2>
            {section.paragraphs.map((paragraph) => (
              <p key={paragraph} className="text-sm leading-relaxed text-muted-foreground">
                {paragraph}
              </p>
            ))}
            {section.bullets && (
              <ul className="list-disc space-y-1.5 pl-5 text-sm leading-relaxed text-muted-foreground">
                {section.bullets.map((bullet) => (
                  <li key={bullet}>{bullet}</li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>

      <footer className="space-y-3 border-t pt-6 text-sm text-muted-foreground">
        <p>
          See also our{' '}
          <Link href="/privacy" className="font-medium text-foreground underline-offset-4 hover:underline">
            Privacy Policy
          </Link>{' '}
          and{' '}
          <Link href="/about" className="font-medium text-foreground underline-offset-4 hover:underline">
            About WearMix
          </Link>
          .
        </p>
        <p>
          WearMix is a product of{' '}
          <a href="https://insidekode.in" className="font-medium text-foreground underline-offset-4 hover:underline">
            InsideKode
          </a>
          . Contact us at{' '}
          <a href="https://insidekode.in/contact" className="font-medium text-foreground underline-offset-4 hover:underline">
            insidekode.in/contact
          </a>
          .
        </p>
      </footer>
    </main>
  );
}
