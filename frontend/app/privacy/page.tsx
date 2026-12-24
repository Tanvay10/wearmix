import type { Metadata } from 'next';
import Link from 'next/link';

import { BrandLogo } from '@/components/brand-logo';

export const metadata: Metadata = {
  title: 'Privacy Policy — Wearmix',
  description: 'How Wearmix handles your personal data.',
  alternates: { canonical: '/privacy' },
};

const SECTIONS: { heading: string; paragraphs: string[]; bullets?: string[] }[] = [
  {
    heading: '1. What we collect',
    paragraphs: ['To provide the service we collect:'],
    bullets: [
      'Account data: your email address, display name, hashed password, timezone and location preferences, and email-verification status;',
      'Your content: garment and outfit photos you upload, wardrobe items, saved outfits and feedback you give;',
      'Usage data: AI usage counts (for free allowances and referrals), referral attribution, and technical logs needed to operate and secure the service;',
      'Session data: cookies/local storage required to keep you signed in and remember preferences such as language.',
    ],
  },
  {
    heading: '2. How we use it',
    paragraphs: [
      'We use your data to operate your account, analyse garment photos you submit, generate outfit suggestions and previews, enforce usage limits and referrals, send account emails (such as verification links), and improve the service.',
      'Photos you submit for AI analysis are sent to our AI provider (Google Gemini) solely to process that request. We do not sell your personal data.',
    ],
  },
  {
    heading: '3. Advertising',
    paragraphs: [
      'Wearmix may display advertising served by Google (for example Google AdSense, Google Ad Manager or AdMob where enabled). Google and its partners may use cookies or similar identifiers to serve and measure ads, including based on your visits to this and other websites. You can learn how Google uses data at policies.google.com/technologies/partner-sites and control ad personalisation in your Google account settings.',
    ],
  },
  {
    heading: '4. Sharing',
    paragraphs: [
      'We share data only with service providers that process it on our behalf (hosting, email delivery, AI processing, advertising measurement), when required by law, or when you explicitly share content (for example family invites or shared links).',
    ],
  },
  {
    heading: '5. Retention and deletion',
    paragraphs: [
      'Account data and your wardrobe content are kept while your account exists. You may request deletion of your account and associated personal data by contacting us through the app; backups containing your data are deleted on their normal rotation cycle.',
    ],
  },
  {
    heading: '6. Your choices',
    paragraphs: [
      'You can update your profile, preferences and wardrobe at any time in Settings. You may also decline cookies in your browser settings, although some features (such as sign-in) require them.',
    ],
  },
  {
    heading: '7. Changes and contact',
    paragraphs: [
      'We may update this policy from time to time and will post the current version here. WearMix is operated by InsideKode; questions about privacy can be raised through the contact options inside the Wearmix app or at insidekode.in/contact.',
    ],
  },
];

export default function PrivacyPage() {
  return (
    <main className="mx-auto w-full max-w-3xl space-y-8 px-4 py-10 sm:px-6">
      <header className="space-y-4">
        <Link href="/" aria-label="Wearmix home" className="inline-block">
          <BrandLogo alt="Wearmix" className="h-auto w-full max-w-[220px]" />
        </Link>
        <h1 className="text-3xl font-bold tracking-tight">Privacy Policy</h1>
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
          <Link href="/terms" className="font-medium text-foreground underline-offset-4 hover:underline">
            Terms &amp; Conditions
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
