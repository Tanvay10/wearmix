import type { AdPlacement } from './adTypes';

function envNumber(value: string | undefined, fallback: number): number {
  const parsed = value ? Number(value) : NaN;
  return Number.isFinite(parsed) && parsed >= 0 ? parsed : fallback;
}

/**
 * Ads are OFF unless explicitly enabled with publisher configuration.
 * Public identifiers only — never put service-account keys or secrets here.
 */
export const adConfig = {
  enabled: process.env.NEXT_PUBLIC_ADS_ENABLED === 'true',

  /** Wait at least this long into an AI job before considering an ad. */
  processingDelayMs: envNumber(process.env.NEXT_PUBLIC_AD_PROCESSING_DELAY_MS, 7000),

  /** Minimum gap between two interstitials, across placements. */
  minimumIntervalMs: envNumber(process.env.NEXT_PUBLIC_AD_MIN_INTERVAL_MS, 180_000),

  /** Hard session cap, regardless of job count. */
  maximumInterstitialsPerSession: envNumber(
    process.env.NEXT_PUBLIC_AD_MAX_PER_SESSION,
    3,
  ),

  placements: {
    garmentDetection: true,
    imageExtraction: true,
    outfitGeneration: true,
  } as Record<AdPlacement, boolean>,

  /** Google Ad Manager (web): network code + out-of-page interstitial unit path. */
  gamNetworkCode: process.env.NEXT_PUBLIC_GAM_NETWORK_CODE ?? '',
  gamInterstitialAdUnit: process.env.NEXT_PUBLIC_GAM_INTERSTITIAL_AD_UNIT ?? '',

  /** IMA (web video): a VAST ad tag URL for an outstream/pre-roll video unit. */
  imaAdTagUrl: process.env.NEXT_PUBLIC_IMA_AD_TAG_URL ?? '',

  /** AdMob (Android via Capacitor): production interstitial unit id. */
  admobAndroidInterstitialId: process.env.NEXT_PUBLIC_ADMOB_ANDROID_INTERSTITIAL_ID ?? '',

  /** Google AdSense publisher ID for the site-wide AdSense loader. */
  adsenseClientId: process.env.NEXT_PUBLIC_ADSENSE_CLIENT_ID ?? '',

  get gamAdUnitPath(): string {
    if (!this.gamNetworkCode || !this.gamInterstitialAdUnit) return '';
    return `/${this.gamNetworkCode}/${this.gamInterstitialAdUnit}`;
  },

  /** True when at least one platform has real inventory configured. */
  get hasInventoryConfig(): boolean {
    return Boolean(this.gamAdUnitPath || this.imaAdTagUrl || this.admobAndroidInterstitialId);
  },

  placementEnabled(placement: AdPlacement): boolean {
    return this.enabled && this.placements[placement] === true;
  },
};

export type AdConfig = typeof adConfig;
