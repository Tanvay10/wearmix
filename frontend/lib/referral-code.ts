const REFERRAL_CODE_KEY = 'wearmix:ref';
const INVITE_CODE_KEY = 'wearmix:invite';
export const REFERRAL_CODE_COOKIE = 'wearmix_ref';
export const INVITE_CODE_COOKIE = 'wearmix_invite';

/** Normalize a friend referral code (8 uppercase alphanumerics). */
export function sanitizeReferralCode(raw: string | null | undefined): string {
  return (raw ?? '').trim().toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 16);
}

/** Normalize a private-beta invitation code (URL-safe token, case-sensitive). */
export function sanitizeInviteCode(raw: string | null | undefined): string {
  return (raw ?? '').trim().replace(/[^A-Za-z0-9_-]/g, '').slice(0, 128);
}

function writeCookie(name: string, value: string, maxAge: number): void {
  document.cookie = `${name}=${encodeURIComponent(value)}; path=/; max-age=${maxAge}; samesite=lax`;
}

function readCookie(name: string): string {
  const entry = document.cookie
    .split('; ')
    .find((part) => part.startsWith(`${name}=`));
  if (!entry) return '';
  try {
    return decodeURIComponent(entry.slice(name.length + 1));
  } catch {
    return entry.slice(name.length + 1);
  }
}

/** Persist a friend referral code from a link across navigation to signup. */
export function rememberReferralCode(code: string): void {
  const clean = sanitizeReferralCode(code);
  if (!clean) return;
  try {
    window.sessionStorage.setItem(REFERRAL_CODE_KEY, clean);
    window.localStorage.setItem(REFERRAL_CODE_KEY, clean);
    writeCookie(REFERRAL_CODE_COOKIE, clean, 60 * 60 * 24 * 30);
  } catch {
    // Storage may be unavailable; the signup page still uses the URL value.
  }
}

/** Persist a beta invitation code from a link across navigation to signup. */
export function rememberInviteCode(code: string): void {
  const clean = sanitizeInviteCode(code);
  if (!clean) return;
  try {
    window.sessionStorage.setItem(INVITE_CODE_KEY, clean);
    window.localStorage.setItem(INVITE_CODE_KEY, clean);
    writeCookie(INVITE_CODE_COOKIE, clean, 60 * 60 * 24 * 30);
  } catch {
    // Storage may be unavailable; the signup page still uses the URL value.
  }
}

export function readReferralCode(): string {
  try {
    return sanitizeReferralCode(
      readCookie(REFERRAL_CODE_COOKIE)
      || window.sessionStorage.getItem(REFERRAL_CODE_KEY)
      || window.localStorage.getItem(REFERRAL_CODE_KEY),
    );
  } catch {
    return '';
  }
}

export function readInviteCode(): string {
  try {
    return sanitizeInviteCode(
      readCookie(INVITE_CODE_COOKIE)
      || window.sessionStorage.getItem(INVITE_CODE_KEY)
      || window.localStorage.getItem(INVITE_CODE_KEY),
    );
  } catch {
    return '';
  }
}

/** Clear referral attribution once the invited account has been registered. */
export function clearReferralCode(): void {
  try {
    window.sessionStorage.removeItem(REFERRAL_CODE_KEY);
    window.localStorage.removeItem(REFERRAL_CODE_KEY);
    writeCookie(REFERRAL_CODE_COOKIE, '', 0);
  } catch {
    // Nothing to clear when storage is unavailable.
  }
}

/** Clear a beta invitation code once it has been used. */
export function clearInviteCode(): void {
  try {
    window.sessionStorage.removeItem(INVITE_CODE_KEY);
    window.localStorage.removeItem(INVITE_CODE_KEY);
    writeCookie(INVITE_CODE_COOKIE, '', 0);
  } catch {
    // Nothing to clear when storage is unavailable.
  }
}
