import type { Metadata, Viewport } from 'next';
import { NextIntlClientProvider } from 'next-intl';
import { getLocale, getMessages } from 'next-intl/server';
import { Analytics } from '@vercel/analytics/next';
import './globals.css';
import { Providers } from './providers';
import { LOCALE_METADATA, type SupportedLocale } from '@/lib/i18n/locales';
import { adConfig } from '@/lib/ads/adConfig';

export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  metadataBase: new URL(
    process.env.NEXT_PUBLIC_SITE_URL ?? process.env.NEXTAUTH_URL ?? 'https://wearmix.vercel.app',
  ),
  title: 'Wearmix',
  description:
    'WearMix — Your wardrobe. Your AI stylist. An AI-powered digital wardrobe and outfit planner that organizes your clothes and suggests outfits from what you own.',
  // Served by app/manifest.ts at /manifest.webmanifest; the filename-based
  // matcher skip keeps middleware from redirecting it to /login.
  manifest: '/manifest.webmanifest',
  appleWebApp: {
    capable: true,
    title: 'Wearmix',
    statusBarStyle: 'black-translucent',
  },
  icons: {
    icon: [
      { url: '/logo.svg', type: 'image/svg+xml', sizes: 'any' },
      { url: '/favicon.ico', sizes: 'any' },
      { url: '/icon-16.png', sizes: '16x16', type: 'image/png' },
      { url: '/icon-32.png', sizes: '32x32', type: 'image/png' },
      { url: '/icon-192.png', sizes: '192x192', type: 'image/png' },
      { url: '/icon-512.png', sizes: '512x512', type: 'image/png' },
    ],
    apple: [
      { url: '/apple-touch-icon.png', sizes: '180x180', type: 'image/png' },
    ],
  },
};

export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
};

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const locale = await getLocale();
  const messages = await getMessages();

  return (
    <html lang={locale} dir={LOCALE_METADATA[locale as SupportedLocale]?.dir ?? 'ltr'} suppressHydrationWarning>
      <head>
        {/* AdSense asks for its loader in <head> on every page; the root
            layout is the only place rendered on all of them. Kept conditional
            so nothing loads without a publisher id. */}
        {adConfig.adsenseClientId && (
          <script
            async
            src={`https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=${encodeURIComponent(adConfig.adsenseClientId)}`}
            crossOrigin="anonymous"
          />
        )}
      </head>
      <body className="font-sans">
        <NextIntlClientProvider messages={messages} locale={locale}>
          <Providers>{children}</Providers>
        </NextIntlClientProvider>
        <Analytics />
      </body>
    </html>
  );
}
