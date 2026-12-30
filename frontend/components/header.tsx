'use client';

import Link from 'next/link';
import { Moon, Sun, LogOut, HelpCircle } from 'lucide-react';
import { useTheme } from 'next-themes';
import { signOut } from 'next-auth/react';
import { Avatar, AvatarFallback, AvatarImage } from '@/components/ui/avatar';
import { Button } from '@/components/ui/button';
import { useAuth } from '@/lib/hooks/use-auth';
import { useAuthConfig } from '@/lib/hooks/use-auth-config';
import { useTranslations } from 'next-intl';
import { BrandLogo } from '@/components/brand-logo';
import { LocaleSwitcher } from '@/components/locale-switcher';
import { useTutorial } from '@/components/how-it-works-modal';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu';

export function Header() {
  const { user } = useAuth();
  const { data: authConfig, isError: authConfigError } = useAuthConfig();
  const { theme, setTheme } = useTheme();
  const { open: openTutorial } = useTutorial();
  const t = useTranslations('nav');

  const toggleTheme = () => {
    setTheme(theme === 'dark' ? 'light' : 'dark');
  };

  const handleLogout = () => {
    // In forward-auth mode the proxy owns the session, so ending it goes
    // through /auth/logout, which clears the session cookies itself before
    // landing on /login. If the auth config cannot be read, take that same
    // route rather than a sign-out a stale proxy session could undo.
    if (authConfigError || authConfig?.forward_auth) {
      window.location.assign('/auth/logout');
      return;
    }
    void signOut({ callbackUrl: '/login' });
  };

  const getInitials = (name?: string | null) => {
    if (!name) return '?';
    return name
      .split(' ')
      .map((n) => n[0])
      .join('')
      .toUpperCase()
      .slice(0, 2);
  };

  return (
    <header className="sticky top-0 z-40 flex h-[calc(4.25rem+env(safe-area-inset-top))] shrink-0 items-center gap-x-4 border-b border-border/70 bg-background/90 px-3 pt-[env(safe-area-inset-top)] backdrop-blur-md sm:gap-x-6 sm:px-6 lg:px-9">
      <Link href="/dashboard" className="mr-auto flex items-center gap-2 lg:hidden" aria-label={t('brandAlt')}>
        <BrandLogo className="h-auto w-[150px] max-w-full" />
      </Link>

      <div className="flex flex-1 gap-x-4 self-stretch lg:gap-x-6">
        <div className="flex flex-1" />
        <div className="flex items-center gap-x-1 sm:gap-x-3 lg:gap-x-6">
          <Button
            variant="ghost"
            size="icon"
            onClick={openTutorial}
            aria-label={t('howItWorks')}
            title={t('howItWorks')}
          >
            <HelpCircle className="h-5 w-5" />
          </Button>

          <Button
            variant="ghost"
            size="icon"
            onClick={toggleTheme}
            aria-label={t('toggleTheme')}
          >
            <Sun className="h-5 w-5 rotate-0 scale-100 transition-all dark:-rotate-90 dark:scale-0" />
            <Moon className="absolute h-5 w-5 rotate-90 scale-0 transition-all dark:rotate-0 dark:scale-100" />
          </Button>

          <LocaleSwitcher />

          <div className="hidden lg:block lg:h-6 lg:w-px lg:bg-border" aria-hidden="true" />

          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="h-10 gap-2 rounded-full px-1.5 sm:px-2" aria-label={user?.display_name || t('userFallback')}>
                <Avatar className="h-8 w-8">
                  <AvatarImage src={user?.avatar_url || ''} alt={user?.display_name || ''} />
                  <AvatarFallback>{getInitials(user?.display_name)}</AvatarFallback>
                </Avatar>
                <span className="hidden max-w-28 truncate text-sm font-medium lg:block">{user?.display_name || t('userFallback')}</span>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-48">
              <DropdownMenuItem onClick={handleLogout} className="cursor-pointer">
                <LogOut className="mr-2 h-4 w-4" />{t('signOut')}
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>
    </header>
  );
}
