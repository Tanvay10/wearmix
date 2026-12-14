import type { AdLifecycleEvent, AiLifecycleEvent } from './adTypes';

type AnalyticsProps = Record<string, string | number | boolean | undefined>;

declare global {
  interface Window {
    gtag?: (...args: unknown[]) => void;
  }
}

/**
 * Ad/AI lifecycle tracking. There is no analytics provider wired into the app
 * yet, so events are dispatched as DOM CustomEvents on `window`
 * (`wearmix:analytics`) for any future collector, and forwarded to gtag when
 * present. Impressions must only be reported from SDK callbacks — callers in
 * the orchestrator/providers are responsible for that honesty.
 */
function track(event: string, props: AnalyticsProps) {
  try {
    window.dispatchEvent(new CustomEvent('wearmix:analytics', { detail: { event, ...props } }));
    window.gtag?.('event', event, props);
  } catch {
    // Analytics must never break the ad or AI flow.
  }
}

export function trackAdEvent(event: AdLifecycleEvent, props: AnalyticsProps = {}) {
  track(event, props);
}

export function trackAiEvent(event: AiLifecycleEvent, props: AnalyticsProps = {}) {
  track(event, props);
}
