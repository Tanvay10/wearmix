import type { LucideIcon } from 'lucide-react';
import {
  BarChart3,
  Compass,
  History,
  Home,
  LayoutGrid,
  ScanLine,
  Settings,
  Shirt,
  ShoppingBag,
  Sparkles,
} from 'lucide-react';

export interface DashboardNavigationItem {
  name: string;
  href: string;
  icon: LucideIcon;
  badge?: string;
}

export interface DashboardNavigationGroup {
  name: string;
  items: DashboardNavigationItem[];
}

export function getDashboardNavigation(t: (key: string) => string): DashboardNavigationGroup[] {
  return [
    {
      name: t('discoverSection'),
      items: [
        { name: t('dashboard'), href: '/dashboard', icon: Home },
        { name: t('suggestOutfit'), href: '/dashboard/suggest', icon: Sparkles },
        { name: t('scanOutfit'), href: '/dashboard/scan', icon: ScanLine },
        { name: t('beforeYouBuy'), href: '/dashboard/before-you-buy', icon: ShoppingBag, badge: t('comingSoon') },
        { name: t('discover'), href: '/dashboard/discover', icon: Compass },
      ],
    },
    {
      name: t('closetSection'),
      items: [
        { name: t('wardrobe'), href: '/dashboard/wardrobe', icon: Shirt },
        { name: t('outfits'), href: '/dashboard/outfits', icon: LayoutGrid },
      ],
    },
    {
      name: t('insightsSection'),
      items: [
        { name: t('history'), href: '/dashboard/history', icon: History },
        { name: t('analytics'), href: '/dashboard/analytics', icon: BarChart3 },
      ],
    },
    {
      name: t('accountSection'),
      items: [
        { name: t('settings'), href: '/dashboard/settings', icon: Settings },
      ],
    },
  ];
}

export function isDashboardRouteActive(pathname: string, href: string): boolean {
  if (href === '/dashboard') return pathname === href;
  if (href === '/dashboard/family') return pathname === href;
  return pathname === href || pathname.startsWith(`${href}/`);
}
