import type { AdShowResult, VideoAdProvider } from '../adTypes';

/**
 * Honest no-inventory provider: used when ads are enabled but no publisher
 * configuration exists yet. It never claims an ad was shown — `show` always
 * resolves not-shown so flows continue to the AI result immediately.
 */
export class MockVideoAdProvider implements VideoAdProvider {
  private warned = false;

  async preload(_placement?: string, _container?: HTMLElement | null): Promise<void> {
    void _placement;
    void _container;
    if (!this.warned) {
      this.warned = true;
      console.warn(
        '[ads] Ads are enabled but no GAM/IMA/AdMob inventory is configured; ' +
          'no ads will be shown. See docs/ADS.md.',
      );
    }
  }

  isReady(): boolean {
    return false;
  }

  async show(_placement?: string, _container?: HTMLElement | null): Promise<AdShowResult> {
    void _placement;
    void _container;
    return { shown: false, dismissed: false, error: 'no_ad_inventory_configured' };
  }

  dispose(): void {}
}
