import { trackAdEvent } from './analytics';
import { adConfig, type AdConfig } from './adConfig';
import {
  canShowAd,
  loadFrequencyState,
  recordAdShown,
  saveFrequencyState,
  type AdFrequencyState,
} from './adFrequency';
import type { AdPlacement, AdShowResult, VideoAdProvider } from './adTypes';
import { AndroidAdMobProvider, isNativeCapacitor } from './providers/androidAdProvider';
import { MockVideoAdProvider } from './providers/mockAdProvider';
import { WebVideoAdProvider } from './providers/webAdProvider';

/**
 * Single entry point for processing-time interstitials.
 *
 * Guarantees: ads never block or gate AI results (callers fire-and-forget
 * `tryShow`), frequency caps are enforced before every show, and a missing/
 * failed ad is always a silent no-op. AI jobs themselves are started by the
 * calling flow before any ad work happens here.
 */
export class AdOrchestrator {
  private readonly provider: VideoAdProvider;
  private frequency: AdFrequencyState;

  constructor(
    private readonly config: AdConfig = adConfig,
    provider?: VideoAdProvider,
    initialFrequency?: AdFrequencyState,
  ) {
    this.provider = provider ?? this.selectProvider();
    this.frequency = initialFrequency ?? loadFrequencyState();
    this.provider.onEvent?.((event) => {
      trackAdEvent(event.type, { placement: event.placement, error: event.error });
    });
  }

  private selectProvider(): VideoAdProvider {
    if (typeof window !== 'undefined' && isNativeCapacitor()) {
      return new AndroidAdMobProvider();
    }
    if (typeof window === 'undefined') return new MockVideoAdProvider();
    return new WebVideoAdProvider();
  }

  getProvider(): VideoAdProvider {
    return this.provider;
  }

  canShowNow(placement: AdPlacement, now = Date.now()): boolean {
    if (!this.config.placementEnabled(placement)) return false;
    return canShowAd(this.frequency, now, this.config);
  }

  /** Preload for an upcoming wait. Never throws; failures are tracked, not surfaced. */
  async preloadFor(placement: AdPlacement, container?: HTMLElement | null): Promise<void> {
    if (!this.config.placementEnabled(placement)) return;
    trackAdEvent('ad_request', { placement });
    try {
      await this.provider.preload(placement, container);
    } catch {
      trackAdEvent('ad_failed', { placement, error: 'preload_exception' });
    }
  }

  /**
   * Show the preloaded ad if eligible right now. Resolves with the show result;
   * callers must not await this before revealing an AI result — dismissal is
   * signalled through the returned promise for flows that want to chain after.
   */
  async tryShow(
    placement: AdPlacement,
    container?: HTMLElement | null,
    now = Date.now(),
  ): Promise<AdShowResult> {
    if (!this.canShowNow(placement, now)) {
      return { shown: false, dismissed: false, error: 'frequency_capped' };
    }
    if (!this.provider.isReady(placement)) {
      return { shown: false, dismissed: false, error: 'ad_not_ready' };
    }
    try {
      const result = await this.provider.show(placement, container);
      if (result.shown) {
        this.frequency = recordAdShown(this.frequency, Date.now());
        saveFrequencyState(this.frequency);
      }
      return result;
    } catch (error) {
      trackAdEvent('ad_failed', {
        placement,
        error: error instanceof Error ? error.message : String(error),
      });
      return { shown: false, dismissed: true, error: 'show_exception' };
    }
  }

  dispose(): void {
    this.provider.dispose();
  }
}

let shared: AdOrchestrator | null = null;

export function getAdOrchestrator(): AdOrchestrator {
  if (!shared) shared = new AdOrchestrator();
  return shared;
}

/** Test hook / provider swap. */
export function setAdOrchestratorForTests(orchestrator: AdOrchestrator | null): void {
  shared = orchestrator;
}
