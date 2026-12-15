'use client';

import { Download, Share } from 'lucide-react';
import { useTranslations } from 'next-intl';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { usePwaInstall } from '@/lib/hooks/use-pwa-install';
import { useState } from 'react';

/**
 * "Install app" entry point: uses the browser's captured install prompt on
 * Chrome/Android, and explains the manual Add-to-Home-Screen steps on iOS
 * Safari (which has no install prompt API). Hidden once installed/standalone.
 */
export function InstallAppButton({ className }: { className?: string }) {
  const t = useTranslations('nav');
  const { canInstall, installed, promptInstall } = usePwaInstall();
  const [helpOpen, setHelpOpen] = useState(false);

  if (installed) return null;

  const handleClick = async () => {
    if (canInstall) {
      await promptInstall();
    } else {
      setHelpOpen(true);
    }
  };

  return (
    <>
      <Button
        type="button"
        variant="outline"
        onClick={handleClick}
        className={className ?? 'w-full justify-start gap-2.5'}
      >
        <Download className="h-[18px] w-[18px]" aria-hidden="true" />
        {t('installApp')}
      </Button>

      <Dialog open={helpOpen} onOpenChange={setHelpOpen}>
        <DialogContent className="w-[calc(100vw-1.5rem)] max-w-sm p-5 sm:p-6">
          <DialogHeader className="text-left">
            <DialogTitle className="flex items-center gap-2">
              <Share className="h-5 w-5 text-primary" />
              {t('installApp')}
            </DialogTitle>
            <DialogDescription>{t('installHelpDescription')}</DialogDescription>
          </DialogHeader>
          <ol className="list-decimal space-y-2 pl-5 text-sm leading-relaxed text-muted-foreground">
            <li>{t('installHelpStep1')}</li>
            <li>{t('installHelpStep2')}</li>
            <li>{t('installHelpStep3')}</li>
          </ol>
        </DialogContent>
      </Dialog>
    </>
  );
}
