import { adConfig, type AdConfig } from './adConfig';

export interface AdFrequencyState {
  shownCount: number;
  lastShownAt: number | null;
}

const STORAGE_KEY = 'wearmix:ads:frequency:v1';

export function emptyFrequencyState(): AdFrequencyState {
  return { shownCount: 0, lastShownAt: null };
}

export function loadFrequencyState(storage: Pick<Storage, 'getItem'> = sessionStorage): AdFrequencyState {
  try {
    const raw = storage.getItem(STORAGE_KEY);
    if (!raw) return emptyFrequencyState();
    const parsed = JSON.parse(raw) as Partial<AdFrequencyState>;
    return {
      shownCount: typeof parsed.shownCount === 'number' ? parsed.shownCount : 0,
      lastShownAt: typeof parsed.lastShownAt === 'number' ? parsed.lastShownAt : null,
    };
  } catch {
    return emptyFrequencyState();
  }
}

export function saveFrequencyState(
  state: AdFrequencyState,
  storage: Pick<Storage, 'setItem'> = sessionStorage,
) {
  try {
    storage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Storage may be unavailable (private mode); in-memory state still applies.
  }
}

/** Frequency rules: session cap + minimum interval since the last interstitial. */
export function canShowAd(
  state: AdFrequencyState,
  now: number,
  config: Pick<AdConfig, 'maximumInterstitialsPerSession' | 'minimumIntervalMs'> = adConfig,
): boolean {
  if (state.shownCount >= config.maximumInterstitialsPerSession) return false;
  if (state.lastShownAt !== null && now - state.lastShownAt < config.minimumIntervalMs) return false;
  return true;
}

export function recordAdShown(state: AdFrequencyState, now: number): AdFrequencyState {
  return { shownCount: state.shownCount + 1, lastShownAt: now };
}
