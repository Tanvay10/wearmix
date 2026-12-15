# Wearmix processing-time video ads (non-rewarded)

Full-screen interstitial video ads shown **during** long AI waits (garment
detection, image extraction, outfit generation, virtual try-on). Ordinary
non-rewarded inventory only: no rewards, coins, unlocks, or result gating.
The AI job always starts immediately and runs independently; if it finishes
while an ad is open, the result appears the moment the ad is dismissed.

**Ads are disabled by default** (`NEXT_PUBLIC_ADS_ENABLED` unset/false) and no
ad is ever faked: without valid publisher configuration the app shows nothing.

## Architecture

```
components/ads/AdProcessingController.tsx   per-flow timer + overlay + status
components/ads/AdStatus.tsx                 honest elapsed-time status messages
lib/ads/adOrchestrator.ts                   provider selection, frequency, analytics
lib/ads/adFrequency.ts                      session cap + minimum interval
lib/ads/adConfig.ts                         env-driven configuration
lib/ads/analytics.ts                        ad_*/ai_job_* events (window CustomEvent + gtag if present)
lib/ads/providers/webAdProvider.ts          IMA (preferred) / GAM interstitial
lib/ads/providers/androidAdProvider.ts      AdMob via Capacitor bridge
lib/ads/providers/mockAdProvider.ts         honest no-inventory fallback (never "shown")
```

Flow: job starts in the calling screen (mutation/query untouched) →
controller preloads → after `processingDelayMs` (7s) if still running and
frequency allows, `tryShow()` → ad dismissal/completion releases the result
for display. Frequency defaults: min 180s between interstitials, max 3 per
session, never on auth screens (not wired there).

Events: `ad_request`, `ad_loaded`, `ad_failed`, `ad_displayed`,
`ad_impression`, `ad_clicked`, `ad_dismissed` (only from real SDK callbacks),
plus `ai_job_started|processing|completed|failed|duration` tracked separately.

## Web (Google Ad Manager / IMA)

Preferred: **IMA SDK** (`ima3.js`) with a VAST tag from a GAM video ad unit —
full control of show timing, official skip/close behaviour, real impression
callbacks. Set `NEXT_PUBLIC_IMA_AD_TAG_URL`.

Alternative: **GAM out-of-page interstitial** (`NEXT_PUBLIC_GAM_NETWORK_CODE` +
`NEXT_PUBLIC_GAM_INTERSTITIAL_AD_UNIT`, a unit created as "Interstitial" /
out-of-page in GAM). **Limitation:** GAM web interstitials may return
non-video creatives or no fill, and Google controls display timing after a
refresh — the requested 7s, during-processing timing is best-effort there.
Do not enable GAM interstitials expecting guaranteed video.

Required GAM setup: publisher account approval → create the video/interstitial
ad unit → generate the VAST tag (IMA) or copy network code + unit path (GAM).

## Google AdSense site tag

Set `NEXT_PUBLIC_ADSENSE_CLIENT_ID` to the public `ca-pub-...` publisher ID.
The root layout then loads Google's AdSense script once in the document head;
when the variable is unset, it does not load the script. This only installs the
site tag—AdSense ad units still need to be configured separately. It is
independent of the processing-time IMA/GAM interstitial provider.

## Android (AdMob via Capacitor)

**Status: no Capacitor project exists in this repo yet** (no `android/`, no
Capacitor packages). The Android provider is implemented against the
Capacitor bridge contract below, ready to activate once a shell exists:

1. `npm i -D @capacitor/cli` + `npm i @capacitor/core @capacitor/android`,
   `npx cap init`, `npx cap add android`.
2. Install an actively maintained AdMob plugin implementing
   `loadInterstitial({adUnitId})`, `showInterstitial(...)` and loaded/shown/
   dismissed/clicked/impression/failed events (e.g. evaluate
   `capacitor-admob-nextgen` at setup time; verify its event names against the
   keyword matching in `androidAdProvider.ts`).
3. Add the AdMob **app ID** to `android/app/src/main/AndroidManifest.xml`
   (`com.google.android.gms.ads.APPLICATION_ID`) — from `ADMOB_ANDROID_APP_ID`.
4. Build with the interstitial unit id in
   `NEXT_PUBLIC_ADMOB_ANDROID_INTERSTITIAL_ID`.
   Google's official **test** interstitial unit
   `ca-app-pub-3940256099942544/1033173712` must be used for development;
   replace only via production configuration (`ADMOB_ANDROID_INTERSTITIAL_UNIT_ID`).

Preload happens when a processing flow starts; the SDK owns the full-screen
display. References are released after dismissal and a fresh preload happens
on the next eligible flow (subject to frequency caps).

## Environment

| Variable | Purpose |
|---|---|
| `NEXT_PUBLIC_ADS_ENABLED` | Master switch (`true` to enable) |
| `NEXT_PUBLIC_AD_PROCESSING_DELAY_MS` | Wait before showing (default 7000) |
| `NEXT_PUBLIC_AD_MIN_INTERVAL_MS` | Min gap between ads (default 180000) |
| `NEXT_PUBLIC_AD_MAX_PER_SESSION` | Session cap (default 3) |
| `NEXT_PUBLIC_GAM_NETWORK_CODE` | GAM network code |
| `NEXT_PUBLIC_GAM_INTERSTITIAL_AD_UNIT` | GAM out-of-page unit path (without network code) |
| `NEXT_PUBLIC_IMA_AD_TAG_URL` | VAST tag URL (IMA web video) |
| `NEXT_PUBLIC_ADSENSE_CLIENT_ID` | AdSense publisher ID (`ca-pub-...`) for the global site tag |
| `NEXT_PUBLIC_ADMOB_ANDROID_INTERSTITIAL_ID` | AdMob interstitial unit (Android) |
| `ADMOB_ANDROID_APP_ID` | AdMob app ID (native manifest, build-time) |
| `ADMOB_ANDROID_INTERSTITIAL_UNIT_ID` | Production unit mirror for native builds |

## Testing status

Unit-tested (`frontend/tests/ad-orchestrator.test.ts`): frequency caps,
disabled-globally, placement-off, not-ready provider, provider exceptions,
single-call-per-show accounting. Live ad delivery (web inventory, Android
device background/resume, GAM approvals) still requires publisher accounts
and a Capacitor Android build — do not enable in production until verified
with Google test inventory on real devices.
