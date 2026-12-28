'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';
import { isAiRoute } from '@/lib/ai-routes';
import { useTranslations } from 'next-intl';
import { getDashboardNavigation, isDashboardRouteActive } from '@/components/navigation-config';
import { BrandLogo } from '@/components/brand-logo';
import { InstallAppButton } from '@/components/install-app-button';
import { useAiUiEnabled } from '@/lib/hooks/use-features';

export function Sidebar() {
  const pathname = usePathname();
  const t = useTranslations('nav');
  const aiUiEnabled = useAiUiEnabled();

  const navigationGroups = getDashboardNavigation(t);

  return (
    <aside className="hidden lg:fixed lg:inset-y-0 lg:z-50 lg:flex lg:w-64 lg:flex-col">
      <div className="scrollbar-subtle flex grow flex-col gap-y-6 overflow-y-auto border-r border-border/70 bg-card/85 px-5 pb-5 backdrop-blur-sm">
        <div className="flex h-[4.25rem] shrink-0 items-center border-b border-border/60">
          <Link href="/dashboard" className="flex items-center gap-3">
            <BrandLogo className="h-auto w-[160px] max-w-full" />
          </Link>
        </div>
        <nav className="flex flex-1 flex-col">
          <ul role="list" className="flex flex-1 flex-col gap-y-5">
            {navigationGroups.map((group) => {
              const groupItems = group.items.filter(
                (item) => aiUiEnabled || !isAiRoute(item.href),
              );
              if (!groupItems.length) return null;
              return (
                <li key={group.name}>
                  <h2 className="mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-muted-foreground/75">
                    {group.name}
                  </h2>
                  <ul role="list" className="-mx-2 space-y-1">
                    {groupItems.map((item) => {
                  const isActive = isDashboardRouteActive(pathname, item.href);
                  return (
                    <li key={item.name}>
                      <Link
                        href={item.href}
                        aria-current={isActive ? 'page' : undefined}
                        className={cn(
                          'group flex min-h-10 items-center gap-x-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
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
              );
            })}
          </ul>
        </nav>
        <div className="border-t border-border/60 pt-4">
          <InstallAppButton />
        </div>
      </div>
    </aside>
  );
}
