'use client';

import { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { X } from 'lucide-react';
import { cn } from '@/lib/utils';
import { isAiRoute } from '@/lib/ai-routes';
import { BrandLogo } from '@/components/brand-logo';
import { InstallAppButton } from '@/components/install-app-button';
import { useAiUiEnabled } from '@/lib/hooks/use-features';
import { useTranslations } from 'next-intl';
import { getDashboardNavigation, isDashboardRouteActive } from '@/components/navigation-config';

interface MobileSidebarProps {
  open: boolean;
  onClose: () => void;
}

export function MobileSidebar({ open, onClose }: MobileSidebarProps) {
  const pathname = usePathname();
  const t = useTranslations('nav');
  const aiUiEnabled = useAiUiEnabled();

  const navigationGroups = getDashboardNavigation(t)
    .map((group) => ({
      ...group,
      items: group.items.filter((item) => aiUiEnabled || !isAiRoute(item.href)),
    }))
    .filter((group) => group.items.length > 0);

  // Close on escape key
  useEffect(() => {
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (open) {
      document.addEventListener('keydown', handleEscape);
      document.body.style.overflow = 'hidden';
    }
    return () => {
      document.removeEventListener('keydown', handleEscape);
      document.body.style.overflow = '';
    };
  }, [open, onClose]);

  return (
    <div className={cn('lg:hidden', !open && 'pointer-events-none')} aria-hidden={!open}>
      {/* Backdrop */}
      <button
        type="button"
        aria-label={t('closeSidebar')}
        tabIndex={open ? 0 : -1}
        className={cn(
          'fixed inset-0 z-50 cursor-default border-0 bg-black/50 p-0 transition-opacity duration-300',
          open ? 'opacity-100' : 'opacity-0'
        )}
        onClick={onClose}
      />

      {/* Sidebar panel */}
      <div
        id="mobile-navigation-drawer"
        role="dialog"
        aria-modal="true"
        aria-label={t('brandAlt')}
        aria-hidden={!open}
        className={cn(
          'fixed inset-y-0 left-0 z-50 w-[min(19rem,88vw)] border-r border-border/70 bg-card shadow-2xl transition-transform duration-300 ease-in-out',
          open ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        {/* Close button */}
        <button
          type="button"
          tabIndex={open ? 0 : -1}
          className="absolute right-4 top-4 inline-flex h-10 w-10 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
          onClick={onClose}
        >
          <span className="sr-only">{t('closeSidebar')}</span>
          <X className="h-6 w-6" />
        </button>

        <div className="scrollbar-subtle flex h-full flex-col gap-y-6 overflow-y-auto px-5 pb-5">
          <div className="flex h-[4.25rem] shrink-0 items-center border-b border-border/60">
            <Link href="/dashboard" tabIndex={open ? 0 : -1} className="flex items-center gap-3" onClick={onClose}>
              <BrandLogo className="h-auto w-[160px] max-w-full" />
            </Link>
          </div>
          <nav aria-label={t('brandName')} className="flex flex-1 flex-col pb-4">
            <ul role="list" className="space-y-6">
              {navigationGroups.map((group) => (
                <li key={group.name}>
                  <h2 className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground/75">{group.name}</h2>
                  <ul role="list" className="-mx-2 space-y-1">
                    {group.items.map((item) => {
                      const isActive = isDashboardRouteActive(pathname, item.href);
                      return (
                        <li key={item.href}>
                          <Link
                            href={item.href}
                            tabIndex={open ? 0 : -1}
                            onClick={onClose}
                            aria-current={isActive ? 'page' : undefined}
                            className={cn(
                              'group flex min-h-11 items-center gap-x-3 rounded-xl px-3 py-2 text-sm font-medium transition-colors',
                              isActive
                                ? 'bg-primary/10 font-semibold text-primary'
                                : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                            )}
                          >
                            <item.icon className="h-[18px] w-[18px] shrink-0" aria-hidden="true" />
                            {item.name}
                            {item.badge && (
                              <span className="ml-auto shrink-0 rounded-full bg-primary/10 px-2 py-0.5 text-[10px] font-semibold text-primary">
                                {item.badge}
                              </span>
                            )}
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                </li>
              ))}
            </ul>
          </nav>
          <InstallAppButton className="mt-2 w-full justify-start gap-2.5" />
        </div>
      </div>
    </div>
  );
}
