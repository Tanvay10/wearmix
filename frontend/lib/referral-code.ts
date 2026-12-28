const REFERRAL_CODE_KEY = 'wearmix:ref';
export const REFERRAL_CODE_COOKIE = 'wearmix_ref';

/** Normalize an invite code coming from a URL, cookie or storage. */
export function sanitizeReferralCode(raw: string | null | undefined): string {
  return (raw ?? '').trim().toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 16);
}

/** Persist an invite code from a referral link across navigation to signup. */
export function rememberReferralCode(code: string): void {
  const clean = sanitizeReferralCode(code);
  if (!clean) return;
  try {
    window.sessionStorage.setItem(REFERRAL_CODE_KEY, clean);
    window.localStorage.setItem(REFERRAL_CODE_KEY, clean);
    document.cookie = `${REFERRAL_CODE_COOKIE}=${clean}; path=/; max-age=${60 * 60 * 24 * 30}; samesite=lax`;
  } catch {
    // Storage may be unavailable; the signup page still uses the URL value.
  }
}

export function readReferralCode(): string {
  try {
    const fromCookie = document.cookie
      .split('; ')
      .find((entry) => entry.startsWith(`${REFERRAL_CODE_COOKIE}=`))
      ?.split('=')[1];
    const fromStorage = window.sessionStorage.getItem(REFERRAL_CODE_KEY)
      || window.localStorage.getItem(REFERRAL_CODE_KEY);
    return sanitizeReferralCode(fromCookie || fromStorage);
  } catch {
    return '';
  }
}

/** Clear attribution once the invited account has been registered. */
export function clearReferralCode(): void {
  try {
    window.sessionStorage.removeItem(REFERRAL_CODE_KEY);
    window.localStorage.removeItem(REFERRAL_CODE_KEY);
    document.cookie = `${REFERRAL_CODE_COOKIE}=; path=/; max-age=0; samesite=lax`;
  } catch {
    // Nothing to clear when storage is unavailable.
  }
}
