'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { MoreHorizontal, Home, LayoutGrid, Shirt, Sparkles } from 'lucide-react';
import { cn } from '@/lib/utils';
import { isAiRoute } from '@/lib/ai-routes';
import { useAiUiEnabled } from '@/lib/hooks/use-features';
import { useTranslations } from 'next-intl';

interface MobileNavProps {
  onOpenMenu?: () => void;
  menuOpen?: boolean;
}

export function MobileNav({ onOpenMenu, menuOpen }: MobileNavProps) {
  const pathname = usePathname();
  const t = useTranslations('nav');
  const aiUiEnabled = useAiUiEnabled();

  const navigation = [
    { name: t('dashboard'), href: '/dashboard', icon: Home },
    { name: t('wardrobe'), href: '/dashboard/wardrobe', icon: Shirt },
    { name: t('suggest'), href: '/dashboard/suggest', icon: Sparkles },
    { name: t('outfits'), href: '/dashboard/outfits', icon: LayoutGrid },
  ].filter((item) => aiUiEnabled || !isAiRoute(item.href));

  const isPrimaryActive = navigation.some((item) =>
    item.href === '/dashboard'
      ? pathname === item.href
      : pathname === item.href || pathname.startsWith(`${item.href}/`)
  );

  return (
    <nav
      aria-label={t('mobileNavigation')}
      className="fixed inset-x-0 bottom-0 z-50 border-t border-border/70 bg-background/95 pb-[env(safe-area-inset-bottom)] shadow-[0_-8px_24px_hsl(var(--foreground)/.06)] backdrop-blur-xl lg:hidden"
    >
      <div className="mx-auto flex h-[4.25rem] max-w-xl items-center justify-around px-1">
        {navigation.map((item) => {
          const isActive = item.href === '/dashboard'
            ? pathname === item.href
            : pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={isActive ? 'page' : undefined}
              className={cn(
                'flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-1 py-1.5 text-[10px] font-medium transition-colors active:scale-95',
                isActive ? 'text-primary' : 'text-muted-foreground hover:text-foreground'
              )}
            >
              <span className={cn('grid h-8 w-12 place-items-center rounded-full transition-colors', isActive && 'bg-primary/10')}>
                <item.icon className="h-[19px] w-[19px]" aria-hidden="true" />
              </span>
              <span className="max-w-full truncate">{item.name}</span>
            </Link>
          );
        })}
        <button
          type="button"
          aria-controls="mobile-navigation-drawer"
          aria-expanded={menuOpen ?? false}
          aria-label={t('more')}
          onClick={onOpenMenu}
          className={cn(
            'flex min-w-0 flex-1 flex-col items-center justify-center gap-1 rounded-xl px-1 py-1.5 text-[10px] font-medium transition-colors active:scale-95',
            !isPrimaryActive ? 'text-primary' : 'text-muted-foreground hover:text-foreground'
          )}
        >
          <span className={cn('grid h-8 w-12 place-items-center rounded-full transition-colors', !isPrimaryActive && 'bg-primary/10')}>
            <MoreHorizontal className="h-[19px] w-[19px]" aria-hidden="true" />
          </span>
          <span>{t('more')}</span>
        </button>
      </div>
    </nav>
  );
}
