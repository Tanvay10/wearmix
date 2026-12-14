export type AdPlacement =
  | 'garmentDetection'
  | 'imageExtraction'
  | 'outfitGeneration'
  | 'virtualTryOn';

/** Genuine SDK lifecycle events only — never preloads/requests as impressions. */
export type AdLifecycleEvent =
  | 'ad_request'
  | 'ad_loaded'
  | 'ad_failed'
  | 'ad_displayed'
  | 'ad_impression'
  | 'ad_clicked'
  | 'ad_dismissed';

export type AiLifecycleEvent =
  | 'ai_job_started'
  | 'ai_job_processing'
  | 'ai_job_completed'
  | 'ai_job_failed'
  | 'ai_job_duration';

export interface AdShowResult {
  shown: boolean;
  dismissed: boolean;
  error?: string;
}

export interface AdProviderEvent {
  type: AdLifecycleEvent;
  placement?: AdPlacement;
  error?: string;
}

/**
 * Common surface for the platform ad adapters (GAM/IMA on web, AdMob on
 * Android). `show` resolves when the ad is dismissed or errors — never because
 * a video finished "successfully" as a reward (this is non-rewarded inventory).
 */
export interface VideoAdProvider {
  preload(placement: AdPlacement, container?: HTMLElement | null): Promise<void>;
  isReady(placement: AdPlacement): boolean;
  show(placement: AdPlacement, container?: HTMLElement | null): Promise<AdShowResult>;
  dispose(): void;
  /** Providers report real SDK callbacks here; orchestrator forwards to analytics. */
  onEvent?(listener: (event: AdProviderEvent) => void): void;
}
