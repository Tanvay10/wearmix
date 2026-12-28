'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { Loader2 } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { Sidebar } from '@/components/sidebar';
import { MobileSidebar } from '@/components/mobile-sidebar';
import { MobileNav } from '@/components/mobile-nav';
import { Header } from '@/components/header';
import { AiRouteGuard } from '@/components/ai-route-guard';
import { OfflineIndicator } from '@/components/offline-indicator';
import { UploadQueueIndicator } from '@/components/upload-queue-indicator';
import { ImageLightbox } from '@/components/image-lightbox';
import { LightboxProvider } from '@/lib/lightbox-context';
import { HowItWorksProvider } from '@/components/how-it-works-modal';
import { useAuth } from '@/lib/hooks/use-auth';
import { BetaUsageTracker } from '@/components/beta-usage-tracker';
import { BrandLogo } from '@/components/brand-logo';

export default function DashboardLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const t = useTranslations('dashboard');

  const { user, isAuthenticated, isLoading, error } = useAuth();

  useEffect(() => {
    // If auth check completed and user is not authenticated, redirect to login
    if (!isLoading && !isAuthenticated) {
      router.push('/login');
    }
  }, [isLoading, isAuthenticated, router]);

  // Check onboarding status from API user
  useEffect(() => {
    if (user && user.onboarding_completed === false) {
      router.push('/onboarding');
    }
  }, [user, router]);

  if (isLoading) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-6">
        <BrandLogo alt="Wearmix" className="h-auto w-40 max-w-full" />
        <div className="flex flex-col items-center gap-3">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="text-sm text-muted-foreground">{t('layout.loading')}</p>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return (
    <LightboxProvider>
      <HowItWorksProvider
        userId={user?.id}
        autoOpen={Boolean(user?.id) && user?.onboarding_completed !== false}
      >
        <div className="min-h-screen bg-background">
          <BetaUsageTracker />
          <Sidebar />
          <MobileSidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
          <div className="min-h-screen lg:pl-64">
            <Header />
            <main className="overflow-x-hidden px-3 pb-[calc(5.5rem+env(safe-area-inset-bottom))] pt-5 sm:px-7 sm:pt-9 lg:px-10 lg:pb-10">
              <div className="mx-auto w-full max-w-[1680px]">
                <AiRouteGuard>{children}</AiRouteGuard>
              </div>
            </main>
          </div>
          <MobileNav onOpenMenu={() => setSidebarOpen(true)} menuOpen={sidebarOpen} />
          <OfflineIndicator />
          <UploadQueueIndicator />
          <ImageLightbox />
        </div>
      </HowItWorksProvider>
    </LightboxProvider>
  );
}
