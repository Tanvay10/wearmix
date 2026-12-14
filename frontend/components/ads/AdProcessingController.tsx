'use client';

import { useEffect, useRef, useState } from 'react';

import { trackAiEvent } from '@/lib/ads/analytics';
import { adConfig } from '@/lib/ads/adConfig';
import { getAdOrchestrator, type AdOrchestrator } from '@/lib/ads/adOrchestrator';
import type { AdPlacement } from '@/lib/ads/adTypes';
import { AdStatus } from './AdStatus';

interface AdProcessingControllerProps {
  placement: AdPlacement;
  /** True while the underlying AI job is running. The job itself is owned by
   * the calling flow (mutation/query) and is never started/stopped by ads. */
  active: boolean;
  /** Fired once when the job has finished AND no ad is on screen. */
  onResultReady?: () => void;
  /** Injection seam for tests. */
  orchestrator?: AdOrchestrator;
}

/**
 * Shows a full-screen interstitial during long AI waits — after a delay, only
 * if the job is still running and frequency caps allow. The AI result is never
 * gated on the ad: if it finishes while an ad is open, `onResultReady` fires
 * the moment the ad closes; if no ad shows, it fires immediately on finish.
 * Render it once per processing surface; it renders only an overlay + status.
 */
export function AdProcessingController({
  placement,
  active,
  onResultReady,
  orchestrator,
}: AdProcessingControllerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [adOpen, setAdOpen] = useState(false);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const activeRef = useRef(active);
  const adOpenRef = useRef(false);
  const readyNotifiedRef = useRef(false);
  const onResultReadyRef = useRef(onResultReady);
  onResultReadyRef.current = onResultReady;

  useEffect(() => {
    activeRef.current = active;
    if (!active) {
      if (readyNotifiedRef.current) return;
      readyNotifiedRef.current = true;
      if (!adOpenRef.current) onResultReadyRef.current?.();
    }
  }, [active]);

  useEffect(() => {
    if (!active) {
      setStartedAt(null);
      return;
    }
    readyNotifiedRef.current = false;
    const started = Date.now();
    setStartedAt(started);
    trackAiEvent('ai_job_started', { placement });

    const ads = orchestrator ?? getAdOrchestrator();
    void ads.preloadFor(placement, containerRef.current);

    const timer = window.setTimeout(async () => {
      if (!activeRef.current) return; // finished before the delay: result only
      if (!ads.canShowNow(placement)) return;
      trackAiEvent('ai_job_processing', { placement, elapsedMs: Date.now() - started });
      adOpenRef.current = true;
      setAdOpen(true);
      try {
        await ads.tryShow(placement, containerRef.current);
      } finally {
        adOpenRef.current = false;
        setAdOpen(false);
        trackAiEvent('ai_job_duration', { placement, elapsedMs: Date.now() - started });
        if (!activeRef.current && !readyNotifiedRef.current) {
          readyNotifiedRef.current = true;
          onResultReadyRef.current?.();
        }
      }
    }, adConfig.processingDelayMs);

    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [active, placement]);

  return (
    <>
      {adConfig.enabled && active && startedAt !== null && !adOpen && (
        <AdStatus startedAt={startedAt} />
      )}
      <div
        ref={containerRef}
        aria-hidden={!adOpen}
        className={
          adOpen
            ? 'fixed inset-0 z-[90] bg-black'
            : 'pointer-events-none fixed inset-0 z-[90] h-0 overflow-hidden'
        }
      />
    </>
  );
}
