import { adConfig } from '../adConfig';
import type { AdLifecycleEvent, AdPlacement, AdProviderEvent, AdShowResult, VideoAdProvider } from '../adTypes';
import { MockVideoAdProvider } from './mockAdProvider';

/* eslint-disable @typescript-eslint/no-explicit-any -- Capacitor bridge is untyped here. */

/**
 * Capacitor bridge contract this provider expects from an installed AdMob
 * plugin (see docs/ADS.md for the evaluated plugin + setup):
 *
 *   loadInterstitial({ adUnitId }) / showInterstitial({ adUnitId? })
 *   events: *Loaded, *FailedToLoad, *Shown, *Dismissed, *Clicked, *Impression
 *
 * Event names differ slightly between plugins, so listeners are matched by
 * keyword rather than one exact spelling. If no native plugin is present
 * (plain web/PWA), this provider is simply not selected by the orchestrator.
 */
interface AdMobPluginHandle {
  remove: () => Promise<void>;
}

interface AdMobPlugin {
  loadInterstitial(options: { adUnitId: string }): Promise<void>;
  showInterstitial(options?: { adUnitId?: string }): Promise<void>;
  addListener(
    eventName: string,
    listener: (event: unknown) => void,
  ): Promise<AdMobPluginHandle>;
}

const LISTENED_EVENTS = [
  'interstitialAdLoaded',
  'onInterstitialAdLoaded',
  'interstitialAdFailedToLoad',
  'onInterstitialAdFailedToLoad',
  'interstitialAdShown',
  'onInterstitialAdShowed',
  'interstitialAdDismissed',
  'onInterstitialAdDismissed',
  'interstitialAdClicked',
  'onInterstitialAdClicked',
  'interstitialAdImpression',
  'onInterstitialAdImpression',
  'interstitialAdFailedToShow',
  'onInterstitialAdFailedToShow',
] as const;

function classify(eventName: string): AdLifecycleEvent | null {
  const name = eventName.toLowerCase();
  if (name.includes('failedtoshow') || name.includes('failedtoload')) return 'ad_failed';
  if (name.includes('dismiss')) return 'ad_dismissed';
  if (name.includes('impression')) return 'ad_impression';
  if (name.includes('click')) return 'ad_clicked';
  if (name.includes('show')) return 'ad_displayed';
  if (name.includes('loaded')) return 'ad_loaded';
  return null;
}

export function resolveCapacitorAdMobPlugin(): AdMobPlugin | null {
  const capacitor = (window as any).Capacitor;
  if (!capacitor) return null;
  const plugins = capacitor.Plugins ?? {};
  const direct =
    plugins.AdMobInterstitial ?? plugins.AdMob ?? plugins.AdMobNextGen ?? null;
  const candidate = direct as { loadInterstitial?: unknown; showInterstitial?: unknown } | null;
  if (
    candidate &&
    typeof candidate.loadInterstitial === 'function' &&
    typeof candidate.showInterstitial === 'function'
  ) {
    return direct as AdMobPlugin;
  }
  if (typeof capacitor.registerPlugin === 'function') {
    try {
      const registered = capacitor.registerPlugin('AdMobInterstitial') as Partial<AdMobPlugin>;
      if (
        typeof registered?.loadInterstitial === 'function' &&
        typeof registered?.showInterstitial === 'function'
      ) {
        return registered as AdMobPlugin;
      }
    } catch {
      return null;
    }
  }
  return null;
}

export function isNativeCapacitor(): boolean {
  const capacitor = (window as any).Capacitor;
  return Boolean(capacitor?.isNativePlatform?.());
}

export class AndroidAdMobProvider implements VideoAdProvider {
  private readonly listeners = new Set<(event: AdProviderEvent) => void>();
  private readonly mock = new MockVideoAdProvider();
  private plugin: AdMobPlugin | null = null;
  private ready = false;
  private handles: AdMobPluginHandle[] = [];
  private pendingShow: ((result: AdShowResult) => void) | null = null;
  private pendingLoad: ((loaded: boolean) => void) | null = null;
  private placement: AdPlacement | undefined;

  onEvent(listener: (event: AdProviderEvent) => void): void {
    this.listeners.add(listener);
  }

  private emit(type: AdLifecycleEvent, error?: string) {
    this.listeners.forEach((listener) => listener({ type, placement: this.placement, error }));
  }

  private adUnitId(): string {
    return adConfig.admobAndroidInterstitialId;
  }

  private ensurePlugin(): AdMobPlugin | null {
    if (this.plugin) return this.plugin;
    this.plugin = resolveCapacitorAdMobPlugin();
    if (this.plugin) this.attachListeners(this.plugin);
    return this.plugin;
  }

  private attachListeners(plugin: AdMobPlugin) {
    for (const eventName of LISTENED_EVENTS) {
      plugin
        .addListener(eventName, () => {
          const type = classify(eventName);
          if (!type) return;
          this.emit(type, type === 'ad_failed' ? eventName : undefined);
          if (type === 'ad_loaded') {
            this.ready = true;
            this.pendingLoad?.(true);
            this.pendingLoad = null;
          }
          if (type === 'ad_failed' && this.pendingLoad) {
            this.pendingLoad(false);
            this.pendingLoad = null;
          }
          if ((type === 'ad_dismissed' || type === 'ad_failed') && this.pendingShow) {
            const resolveShow = this.pendingShow;
            this.pendingShow = null;
            this.ready = false;
            resolveShow({ shown: type === 'ad_dismissed', dismissed: true, error: type === 'ad_failed' ? 'admob_failed_to_show' : undefined });
          }
        })
        .then((handle) => this.handles.push(handle))
        .catch(() => undefined);
    }
  }

  async preload(placement: AdPlacement): Promise<void> {
    this.placement = placement;
    const plugin = this.ensurePlugin();
    if (!plugin || !this.adUnitId()) {
      await this.mock.preload(placement);
      this.emit('ad_failed', 'admob_plugin_or_unit_missing');
      return;
    }
    if (this.ready) return;
    try {
      const loaded = new Promise<boolean>((resolve) => {
        this.pendingLoad = resolve;
        window.setTimeout(() => {
          if (this.pendingLoad === resolve) {
            this.pendingLoad = null;
            resolve(false);
          }
        }, 15_000);
      });
      await plugin.loadInterstitial({ adUnitId: this.adUnitId() });
      // Some plugins resolve loadInterstitial only once loaded; the event above
      // is the source of truth, the promise is a fallback signal.
      const ok = await loaded;
      if (!ok && !this.ready) this.emit('ad_failed', 'admob_load_timeout');
    } catch (error) {
      this.emit('ad_failed', error instanceof Error ? error.message : String(error));
    }
  }

  isReady(): boolean {
    return this.ready && Boolean(this.ensurePlugin());
  }

  async show(placement: AdPlacement): Promise<AdShowResult> {
    this.placement = placement;
    const plugin = this.ensurePlugin();
    if (!plugin || !this.ready) {
      return { shown: false, dismissed: false, error: 'ad_not_ready' };
    }
    return new Promise<AdShowResult>((resolve) => {
      this.pendingShow = resolve;
      window.setTimeout(() => {
        if (this.pendingShow === resolve) {
          this.pendingShow = null;
          this.ready = false;
          resolve({ shown: false, dismissed: true, error: 'admob_show_timeout' });
        }
      }, 60_000);
      plugin.showInterstitial({ adUnitId: this.adUnitId() }).catch((error) => {
        this.emit('ad_failed', error instanceof Error ? error.message : String(error));
        if (this.pendingShow === resolve) {
          this.pendingShow = null;
          this.ready = false;
          resolve({ shown: false, dismissed: true, error: 'admob_show_failed' });
        }
      });
    });
  }

  dispose(): void {
    this.handles.forEach((handle) => void handle.remove().catch(() => undefined));
    this.handles = [];
    this.plugin = null;
    this.ready = false;
    this.pendingShow = null;
    this.pendingLoad = null;
  }
}
