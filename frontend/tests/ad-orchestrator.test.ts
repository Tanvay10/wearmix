import { describe, expect, it, vi } from 'vitest';

import { AdOrchestrator } from '@/lib/ads/adOrchestrator';
import type { AdConfig } from '@/lib/ads/adConfig';
import { canShowAd, emptyFrequencyState, recordAdShown } from '@/lib/ads/adFrequency';
import type { AdProviderEvent, AdShowResult, VideoAdProvider } from '@/lib/ads/adTypes';

function testConfig(overrides: Partial<AdConfig> = {}): AdConfig {
  return {
    enabled: true,
    processingDelayMs: 7000,
    minimumIntervalMs: 180_000,
    maximumInterstitialsPerSession: 3,
    placements: {
      garmentDetection: true,
      imageExtraction: true,
      outfitGeneration: true,
      virtualTryOn: true,
    },
    gamNetworkCode: '',
    gamInterstitialAdUnit: '',
    imaAdTagUrl: '',
    admobAndroidInterstitialId: '',
    gamAdUnitPath: '',
    hasInventoryConfig: false,
    placementEnabled(placement) {
      return this.enabled && this.placements[placement] === true;
    },
    ...overrides,
  } as AdConfig;
}

class FakeProvider implements VideoAdProvider {
  ready = true;
  showResult: AdShowResult = { shown: true, dismissed: true };
  preloaded: string[] = [];
  shown: string[] = [];
  private listener: ((event: AdProviderEvent) => void) | null = null;

  async preload(placement: string): Promise<void> {
    this.preloaded.push(placement);
    this.listener?.({ type: 'ad_loaded', placement: placement as never });
  }
  isReady(): boolean {
    return this.ready;
  }
  async show(placement: string): Promise<AdShowResult> {
    this.shown.push(placement);
    if (this.showResult.shown) {
      this.listener?.({ type: 'ad_impression', placement: placement as never });
      this.listener?.({ type: 'ad_dismissed', placement: placement as never });
    }
    return this.showResult;
  }
  dispose(): void {}
  onEvent(listener: (event: AdProviderEvent) => void): void {
    this.listener = listener;
  }
}

describe('ad frequency caps', () => {
  it('enforces the session cap', () => {
    let state = emptyFrequencyState();
    const now = 1_000_000;
    for (let i = 0; i < 3; i += 1) {
      expect(canShowAd(state, now + i * 200_000)).toBe(true);
      state = recordAdShown(state, now + i * 200_000);
    }
    expect(canShowAd(state, now + 10 * 200_000)).toBe(false);
  });

  it('enforces the minimum interval', () => {
    const state = recordAdShown(emptyFrequencyState(), 1000);
    expect(canShowAd(state, 1000 + 179_999)).toBe(false);
    expect(canShowAd(state, 1000 + 180_000)).toBe(true);
  });
});

describe('AdOrchestrator', () => {
  it('shows a ready ad and records frequency only on a real show', async () => {
    const provider = new FakeProvider();
    const orchestrator = new AdOrchestrator(testConfig(), provider, emptyFrequencyState());

    await orchestrator.preloadFor('virtualTryOn');
    const result = await orchestrator.tryShow('virtualTryOn', null, 1000);

    expect(result.shown).toBe(true);
    expect(provider.shown).toEqual(['virtualTryOn']);
    // Second immediate attempt is interval-capped.
    const second = await orchestrator.tryShow('virtualTryOn', null, 2000);
    expect(second.shown).toBe(false);
    expect(second.error).toBe('frequency_capped');
  });

  it('does not show when the provider is not ready (AI result unaffected)', async () => {
    const provider = new FakeProvider();
    provider.ready = false;
    const orchestrator = new AdOrchestrator(testConfig(), provider, emptyFrequencyState());

    const result = await orchestrator.tryShow('garmentDetection', null, 1000);

    expect(result).toEqual({ shown: false, dismissed: false, error: 'ad_not_ready' });
    expect(provider.shown).toEqual([]);
  });

  it('never shows when ads are disabled globally or for the placement', async () => {
    const provider = new FakeProvider();
    const disabled = new AdOrchestrator(
      testConfig({ enabled: false }),
      provider,
      emptyFrequencyState(),
    );
    expect((await disabled.tryShow('virtualTryOn', null, 1000)).shown).toBe(false);

    const placementOff = new AdOrchestrator(
      testConfig({
        placements: {
          garmentDetection: true,
          imageExtraction: true,
          outfitGeneration: true,
          virtualTryOn: false,
        },
      }),
      provider,
      emptyFrequencyState(),
    );
    expect(placementOff.canShowNow('virtualTryOn', 1000)).toBe(false);
    expect(provider.shown).toEqual([]);
  });

  it('swallows provider exceptions and reports not shown', async () => {
    const provider = new FakeProvider();
    provider.show = vi.fn(async () => {
      throw new Error('sdk exploded');
    });
    const orchestrator = new AdOrchestrator(testConfig(), provider, emptyFrequencyState());

    const result = await orchestrator.tryShow('outfitGeneration', null, 1000);

    expect(result.shown).toBe(false);
    expect(result.error).toBe('show_exception');
  });
});
