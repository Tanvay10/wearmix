'use client';

import React from 'react';
import Link from 'next/link';
import { useTranslations } from 'next-intl';
import { CheckCircle2, Lock, Shirt } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { useWardrobeProgress } from '@/lib/hooks/use-scan-credits';

export function WardrobeProgressCard() {
  const t = useTranslations('dashboard');
  const { data: progress, isLoading } = useWardrobeProgress();

  if (isLoading) {
    return (
      <Card>
        <CardContent className="space-y-3 py-6">
          <div className="h-5 w-48 animate-pulse rounded bg-muted" />
          <div className="h-10 w-full animate-pulse rounded bg-muted" />
        </CardContent>
      </Card>
    );
  }

  if (!progress) return null;

  const { valid_count: count, required, unlocked, remaining } = progress;
  const percentage = Math.min(100, Math.round((count / required) * 100));

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle className="flex items-center gap-2 font-serif text-xl tracking-tight">
          {unlocked ? (
            <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" aria-hidden="true" />
          ) : (
            <Lock className="h-5 w-5 text-amber-600 dark:text-amber-400" aria-hidden="true" />
          )}
          {t('wardrobeProgress.title')}
        </CardTitle>
        <p className="text-sm text-muted-foreground">{t('wardrobeProgress.subtitle')}</p>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="flex items-center justify-between text-sm">
            <span className="text-muted-foreground">
              {t('wardrobeProgress.itemsAdded', { count, required })}
            </span>
            <span className="font-medium">{percentage}%</span>
          </div>
          <div 
            className="mt-2 h-2 overflow-hidden rounded-full bg-muted" 
            role="progressbar" 
            aria-valuenow={count} 
            aria-valuemin={0} 
            aria-valuemax={required}
          >
            <div 
              className={`h-full rounded-full transition-all duration-500 ${
                unlocked ? 'bg-emerald-500' : 'bg-primary'
              }`} 
              style={{ width: `${percentage}%` }} 
            />
          </div>
        </div>

        {!unlocked ? (
          <>
            <p className="text-sm text-muted-foreground">
              {t('wardrobeProgress.almostThere')}
            </p>
            <p className="text-sm font-medium">
              {t('wardrobeProgress.remaining', { count: remaining })}
            </p>
            <div className="flex flex-wrap gap-2">
              <Button asChild size="sm" className="gap-1.5">
                <Link href="/dashboard/wardrobe">
                  <Shirt className="h-3.5 w-3.5" aria-hidden="true" />
                  {t('wardrobeProgress.addClothes')}
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm" className="gap-1.5">
                <Link href="/dashboard/scan">
                  {t('wardrobeProgress.scanOutfit')}
                </Link>
              </Button>
            </div>
          </>
        ) : (
          <div className="rounded-lg bg-emerald-50 p-3 dark:bg-emerald-950/30">
            <p className="text-sm font-medium text-emerald-800 dark:text-emerald-200">
              {t('wardrobeProgress.unlocked')}
            </p>
          </div>
        )}
      </CardContent>
    </Card>
  );
}