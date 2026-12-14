import { adConfig } from '../adConfig';
import type { AdLifecycleEvent, AdPlacement, AdProviderEvent, AdShowResult, VideoAdProvider } from '../adTypes';
import { MockVideoAdProvider } from './mockAdProvider';

/* eslint-disable @typescript-eslint/no-explicit-any -- official SDK globals are untyped here. */

const IMA_SDK_URL = 'https://imasdk.googleapis.com/js/sdkloader/ima3.js';
const GPT_SDK_URL = 'https://securepubads.g.doubleclick.net/tag/js/gpt.js';

function loadScriptOnce(src: string): Promise<void> {
  const existing = document.querySelector(`script[src="${src}"]`);
  if (existing) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = src;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => reject(new Error(`Failed to load ${src}`));
    document.head.appendChild(script);
  });
}

/**
 * Web video ads via official Google SDKs — never a fake player.
 *
 * Two modes, chosen by environment configuration:
 * - IMA (preferred when `NEXT_PUBLIC_IMA_AD_TAG_URL` is set): a VAST tag from a
 *   GAM video ad unit, played in our full-screen overlay with the SDK's own
 *   skip/close behaviour. Full control over show timing.
 * - GAM out-of-page interstitial (when network code + unit are set): Google
 *   controls display timing after a refresh; inventory may be non-video or
 *   empty. See docs/ADS.md before enabling.
 * With neither configured this delegates to the honest no-inventory mock.
 */
export class WebVideoAdProvider implements VideoAdProvider {
  private readonly listeners = new Set<(event: AdProviderEvent) => void>();
  private readonly mock = new MockVideoAdProvider();

  private imaManager: any = null;
  private imaReady = false;
  private imaContainerEl: HTMLElement | null = null;
  private imaCloseButton: HTMLButtonElement | null = null;
  private imaResolve: ((result: AdShowResult) => void) | null = null;
  private imaShown = false;

  private gamSlot: any = null;
  private gamReady = false;
  private gamResolve: ((result: AdShowResult) => void) | null = null;
  private gamShown = false;

  onEvent(listener: (event: AdProviderEvent) => void): void {
    this.listeners.add(listener);
  }

  private emit(type: AdLifecycleEvent, placement?: AdPlacement, error?: string) {
    this.listeners.forEach((listener) => listener({ type, placement, error }));
  }

  private get mode(): 'ima' | 'gam' | 'mock' {
    if (adConfig.imaAdTagUrl) return 'ima';
    if (adConfig.gamAdUnitPath) return 'gam';
    return 'mock';
  }

  async preload(placement: AdPlacement, container?: HTMLElement | null): Promise<void> {
    if (this.mode === 'mock') return this.mock.preload(placement);
    try {
      if (this.mode === 'ima') await this.preloadIma(placement, container);
      else await this.preloadGam(placement);
    } catch (error) {
      this.emit('ad_failed', placement, error instanceof Error ? error.message : String(error));
    }
  }

  isReady(): boolean {
    if (this.mode === 'ima') return this.imaReady;
    if (this.mode === 'gam') return this.gamReady;
    return false;
  }

  async show(placement: AdPlacement, container?: HTMLElement | null): Promise<AdShowResult> {
    if (this.mode === 'mock') return this.mock.show(placement, container);
    return this.mode === 'ima' ? this.showIma(placement) : this.showGam(placement);
  }

  dispose(): void {
    try {
      this.imaManager?.destroy?.();
    } catch {
      // SDK teardown is best-effort.
    }
    this.imaManager = null;
    this.imaReady = false;
    this.removeImaCloseButton();
    try {
      const googletag = (window as any).googletag;
      if (this.gamSlot && googletag?.destroySlots) googletag.destroySlots([this.gamSlot]);
    } catch {
      // best-effort
    }
    this.gamSlot = null;
    this.gamReady = false;
  }

  // ----- IMA ---------------------------------------------------------------

  private async preloadIma(placement: AdPlacement, container?: HTMLElement | null): Promise<void> {
    await loadScriptOnce(IMA_SDK_URL);
    const ima = (window as any).google?.ima;
    if (!ima) throw new Error('IMA SDK unavailable');

    const host =
      container ??
      (() => {
        const el = document.createElement('div');
        el.style.display = 'none';
        document.body.appendChild(el);
        return el;
      })();
    this.imaContainerEl = host;

    const displayContainer = new ima.AdDisplayContainer(host);
    const loader = new ima.AdsLoader(displayContainer);
    loader.addEventListener(ima.AdErrorEvent.Type.AD_ERROR, (event: any) => {
      this.emit('ad_failed', placement, event?.getError?.()?.getMessage?.() ?? 'IMA error');
      this.finishIma({ shown: this.imaShown, dismissed: true, error: 'ima_ad_error' });
    });
    loader.addEventListener(ima.AdsManagerLoadedEvent.Type.ADS_MANAGER_LOADED, (event: any) => {
      this.imaManager = event.getAdsManager();
      this.attachImaManagerListeners(placement);
      this.imaReady = true;
      this.emit('ad_loaded', placement);
    });

    const request = new ima.AdsRequest();
    request.adTagUrl = adConfig.imaAdTagUrl;
    request.linearAdSlotWidth = 640;
    request.linearAdSlotHeight = 360;
    loader.requestAds(request);
  }

  private attachImaManagerListeners(placement: AdPlacement) {
    const ima = (window as any).google.ima;
    const manager = this.imaManager;
    const on = (type: string, handler: (event: any) => void) =>
      manager.addEventListener(type, handler);
    const T: Record<string, string> = ima.AdEvent.Type;

    on(T.CONTENT_PAUSE_REQUESTED, () => {
      this.emit('ad_displayed', placement);
      this.showImaCloseButton(placement, false);
    });
    on(T.IMPRESSION, () => this.emit('ad_impression', placement));
    on(T.CLICK, () => this.emit('ad_clicked', placement));
    on(T.SKIPPABLE_STATE_CHANGED, () => this.showImaCloseButton(placement, true));
    on(T.COMPLETE, () => {
      this.showImaCloseButton(placement, true);
      this.finishIma({ shown: true, dismissed: true });
    });
    on(T.SKIPPED, () => this.finishIma({ shown: true, dismissed: true }));
    on(T.AD_ERROR, () => {
      this.emit('ad_failed', placement, 'IMA ad error');
      this.finishIma({ shown: this.imaShown, dismissed: true, error: 'ima_ad_error' });
    });
  }

  private showImaCloseButton(placement: AdPlacement, enabled: boolean) {
    const host = this.imaContainerEl;
    if (!host) return;
    if (!this.imaCloseButton) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = '✕';
      button.setAttribute('aria-label', 'Close ad');
      button.className =
        'absolute right-4 top-4 z-50 flex h-11 w-11 items-center justify-center rounded-full bg-black/60 text-lg text-white';
      button.addEventListener('click', () => {
        this.emit('ad_dismissed', placement);
        this.finishIma({ shown: true, dismissed: true });
      });
      this.imaCloseButton = button;
      host.appendChild(button);
    }
    // Respect the creative's own skip policy: only enable when skippable/ended.
    let skippable = false;
    try {
      skippable = Boolean(this.imaManager?.getAdSkippableState?.());
    } catch {
      skippable = false;
    }
    const canClose = enabled || skippable;
    this.imaCloseButton.disabled = !canClose;
    this.imaCloseButton.style.opacity = canClose ? '1' : '0.35';
  }

  private removeImaCloseButton() {
    this.imaCloseButton?.remove();
    this.imaCloseButton = null;
  }

  private finishIma(result: AdShowResult) {
    const resolve = this.imaResolve;
    this.imaResolve = null;
    this.imaReady = false;
    this.imaShown = false;
    this.removeImaCloseButton();
    try {
      this.imaManager?.destroy?.();
    } catch {
      // best-effort
    }
    this.imaManager = null;
    resolve?.(result);
  }

  private async showIma(placement: AdPlacement): Promise<AdShowResult> {
    if (!this.imaReady || !this.imaManager) {
      return { shown: false, dismissed: false, error: 'ad_not_ready' };
    }
    const ima = (window as any).google.ima;
    const width = this.imaContainerEl?.clientWidth || window.innerWidth;
    const height = this.imaContainerEl?.clientHeight || window.innerHeight;
    return new Promise<AdShowResult>((resolve) => {
      this.imaResolve = resolve;
      this.imaShown = false;
      this.imaManager.addEventListener(ima.AdEvent.Type.CONTENT_PAUSE_REQUESTED, () => {
        this.imaShown = true;
      });
      try {
        this.imaManager.init(width, height, ima.ViewMode.NORMAL);
        this.imaManager.start();
      } catch (error) {
        this.emit('ad_failed', placement, error instanceof Error ? error.message : String(error));
        this.finishIma({ shown: false, dismissed: false, error: 'ima_start_failed' });
      }
    });
  }

  // ----- GAM out-of-page interstitial --------------------------------------

  private async preloadGam(placement: AdPlacement): Promise<void> {
    await loadScriptOnce(GPT_SDK_URL);
    const googletag = (window as any).googletag;
    if (!googletag) throw new Error('GPT SDK unavailable');

    await new Promise<void>((resolve) => {
      googletag.cmd.push(() => {
        const pubads = googletag.pubads();
        this.gamSlot = pubads.defineOutOfPageUnit(adConfig.gamAdUnitPath, 'INTERSTITIAL');
        this.gamSlot.addService(pubads);
        pubads.addEventListener('slotRenderEnded', (event: any) => {
          if (event.slot !== this.gamSlot) return;
          if (event.creativeId) {
            this.gamReady = true;
            this.emit('ad_loaded', placement);
          } else {
            this.gamReady = false;
            this.emit('ad_failed', placement, 'no_fill');
          }
        });
        pubads.addEventListener('impressionViewable', (event: any) => {
          if (event.slot !== this.gamSlot) return;
          this.gamShown = true;
          this.emit('ad_displayed', placement);
          this.emit('ad_impression', placement);
        });
        pubads.addEventListener('slotVisibilityChanged', (event: any) => {
          if (event.slot !== this.gamSlot || this.gamShown) return;
          if (!event.inViewIfApplicable && this.gamResolve) {
            this.emit('ad_dismissed', placement);
            const resolveGam = this.gamResolve;
            this.gamResolve = null;
            this.gamShown = false;
            resolveGam({ shown: true, dismissed: true });
          }
        });
        pubads.enableServices();
        this.gamReady = true; // defined; true availability is confirmed on refresh
        resolve();
      });
    });
  }

  private async showGam(placement: AdPlacement): Promise<AdShowResult> {
    const googletag = (window as any).googletag;
    if (!this.gamSlot || !googletag) {
      return { shown: false, dismissed: false, error: 'ad_not_ready' };
    }
    return new Promise<AdShowResult>((resolve) => {
      this.gamResolve = resolve;
      this.gamShown = false;
      googletag.cmd.push(() => googletag.pubads().refresh([this.gamSlot]));
      // GAM controls close timing; never trap the user behind a stuck ad.
      window.setTimeout(() => {
        if (this.gamResolve === resolve) {
          this.gamResolve = null;
          resolve({ shown: this.gamShown, dismissed: true, error: this.gamShown ? undefined : 'ad_timeout' });
        }
      }, 30_000);
    });
  }
}
