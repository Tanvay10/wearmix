'use client';

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useTranslations } from 'next-intl';
import { Camera, Check, Gift, Shirt, Sparkles } from 'lucide-react';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import {
  useReferralStats,
  useScanAllowance,
  useWardrobeProgress,
} from '@/lib/hooks/use-scan-credits';

const STORAGE_PREFIX = 'wearmix:how-it-works-seen:';
const STEP_IDS = ['wardrobe', 'scans', 'suggestions', 'referrals'] as const;
type StepId = (typeof STEP_IDS)[number];

const STEP_ICONS: Record<StepId, typeof Shirt> = {
  wardrobe: Shirt,
  scans: Camera,
  suggestions: Sparkles,
  referrals: Gift,
};

const STEP_POINTS: Record<StepId, readonly string[]> = {
  wardrobe: ['manual', 'approved', 'unlock'],
  scans: ['onePhoto', 'weekly', 'safe'],
  suggestions: ['options', 'ownClothes', 'weather'],
  referrals: ['both', 'cap', 'keep'],
};

interface TutorialContextValue {
  open: () => void;
  close: () => void;
}

const TutorialContext = createContext<TutorialContextValue>({ open: () => {}, close: () => {} });

export function useTutorial() {
  return useContext(TutorialContext);
}

function storageKey(userId?: string | null): string | null {
  return userId ? `${STORAGE_PREFIX}${userId}` : null;
}

/** Shows the walkthrough once after login and lets the user reopen it from the header. */
export function HowItWorksProvider({
  children,
  userId,
  autoOpen = false,
}: {
  children: React.ReactNode;
  userId?: string | null;
  autoOpen?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const key = storageKey(userId);

  useEffect(() => {
    if (!autoOpen || !key) return;
    try {
      if (!window.localStorage.getItem(key)) setOpen(true);
    } catch {
      // Storage may be unavailable (private mode); showing the guide is still safe.
      setOpen(true);
    }
  }, [autoOpen, key]);

  const dismiss = useCallback(() => {
    setOpen(false);
    if (key) {
      try {
        window.localStorage.setItem(key, '1');
      } catch {
        // Ignore storage failures; the guide simply reappears next login.
      }
    }
  }, [key]);

  const value = useMemo(
    () => ({ open: () => setOpen(true), close: dismiss }),
    [dismiss],
  );

  return (
    <TutorialContext.Provider value={value}>
      {children}
      <HowItWorksModal open={open} onClose={dismiss} />
    </TutorialContext.Provider>
  );
}

export function HowItWorksModal({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const t = useTranslations('dashboard.tutorial');
  // Limits come from the backend so the walkthrough never drifts from the live plan.
  const { data: allowance } = useScanAllowance();
  const { data: wardrobeProgress } = useWardrobeProgress();
  const { data: referralStats } = useReferralStats();
  const [stepIndex, setStepIndex] = useState(0);

  useEffect(() => {
    if (open) setStepIndex(0);
  }, [open]);

  const step = STEP_IDS[stepIndex];
  const Icon = STEP_ICONS[step];
  const isLast = stepIndex === STEP_IDS.length - 1;
  const params = {
    weekly: allowance?.weekly_total ?? 4,
    required: wardrobeProgress?.required ?? 12,
    limit: referralStats?.monthly_limit ?? 7,
  };

  return (
    <Dialog open={open} onOpenChange={(next) => { if (!next) onClose(); }}>
      <DialogContent className="overflow-hidden rounded-[1.5rem] border-border/60 p-0 sm:max-w-lg">
        <div className="bg-[linear-gradient(135deg,hsl(var(--card))_10%,hsl(var(--accent))_100%)] px-6 pb-6 pt-7 sm:px-8">
          <div className="flex items-center gap-2 pr-8">
            <Sparkles className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
            <span className="eyebrow">{t('eyebrow')}</span>
            <span className="ml-auto text-xs font-medium text-muted-foreground">
              {t('stepOf', { current: stepIndex + 1, total: STEP_IDS.length })}
            </span>
          </div>
          <div className="mt-6 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
            <Icon className="h-7 w-7" aria-hidden="true" />
          </div>
          <DialogHeader className="mt-5 space-y-2 text-left">
            <DialogTitle className="font-serif text-2xl font-semibold tracking-tight">
              {t(`steps.${step}.title`)}
            </DialogTitle>
            <DialogDescription className="text-sm leading-relaxed text-muted-foreground">
              {t(`steps.${step}.description`, params)}
            </DialogDescription>
          </DialogHeader>
        </div>

        <div className="space-y-3 px-6 pb-2 sm:px-8">
          {STEP_POINTS[step].map((point) => (
            <div key={point} className="flex items-start gap-3 text-sm">
              <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
                <Check className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              <span className="leading-relaxed text-foreground/90">
                {t(`steps.${step}.points.${point}`, params)}
              </span>
            </div>
          ))}
        </div>

        <DialogFooter className="flex-row items-center justify-between gap-3 border-t border-border/60 bg-muted/20 px-6 py-4 sm:px-8">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            {STEP_IDS.map((id, index) => (
              <span
                key={id}
                className={`h-1.5 rounded-full transition-all duration-300 ${
                  index === stepIndex ? 'w-6 bg-primary' : 'w-1.5 bg-border'
                }`}
              />
            ))}
          </div>
          <div className="flex items-center gap-2">
            {stepIndex > 0 && (
              <Button variant="ghost" size="sm" onClick={() => setStepIndex((s) => Math.max(0, s - 1))}>
                {t('back')}
              </Button>
            )}
            {!isLast && (
              <Button variant="ghost" size="sm" onClick={onClose}>
                {t('skip')}
              </Button>
            )}
            <Button
              size="sm"
              onClick={() => (isLast ? onClose() : setStepIndex((s) => Math.min(STEP_IDS.length - 1, s + 1)))}
            >
              {isLast ? t('finish') : t('next')}
            </Button>
          </div>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
