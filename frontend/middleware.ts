import { NextResponse, type NextRequest } from 'next/server';
import { getToken, type JWT } from 'next-auth/jwt';
import { clearSessionCookies, sessionCookie } from '@/lib/session-cookies';
import {
  INVITE_CODE_COOKIE,
  REFERRAL_CODE_COOKIE,
  sanitizeInviteCode,
  sanitizeReferralCode,
} from '@/lib/referral-code';

const LOGIN_PATH = '/login';
const SIGNUP_PATH = '/signup';
const PUBLIC_PATHS = [LOGIN_PATH, SIGNUP_PATH, '/beta', '/verify-email', '/forgot-password', '/reset-password', '/terms', '/privacy', '/about', '/features', '/style-guides', '/'];

// PWA assets must never be auth-redirected: browsers fetch the manifest and
// icons before any session exists. A redirect here breaks add-to-homescreen
// (blank app window, wrong/default icon). The matcher also skips file-like
// paths; this guard covers /manifest.json-style routes without dots in the
// negative lookahead edge cases and keeps intent explicit.
const PUBLIC_ASSET_PATHS = ['/manifest.webmanifest', '/manifest.json'];

function isPublicAsset(pathname: string): boolean {
  return PUBLIC_ASSET_PATHS.includes(pathname);
}

function isPublic(pathname: string): boolean {
  return PUBLIC_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

function sessionToken(request: NextRequest): Promise<JWT | null> {
  const { name, secure } = sessionCookie();
  return getToken({ req: request, cookieName: name, secureCookie: secure });
}

const COOKIE_OPTIONS = { path: '/', sameSite: 'lax' as const, maxAge: 60 * 60 * 24 * 30 };

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const params = request.nextUrl.searchParams;
  const fromUrlRef = sanitizeReferralCode(params.get('ref'));
  const fromUrlInvite = sanitizeInviteCode(params.get('code') ?? params.get('invite'));
  const knownRef = fromUrlRef || sanitizeReferralCode(request.cookies.get(REFERRAL_CODE_COOKIE)?.value);
  const knownInvite = fromUrlInvite || sanitizeInviteCode(request.cookies.get(INVITE_CODE_COOKIE)?.value);

  // Carry invite codes across any landing page -> login -> signup redirect
  // (including links opened in WhatsApp or other in-app browsers).
  const withInviteCookies = (response: NextResponse) => {
    if (fromUrlRef) response.cookies.set(REFERRAL_CODE_COOKIE, fromUrlRef, COOKIE_OPTIONS);
    if (fromUrlInvite) response.cookies.set(INVITE_CODE_COOKIE, fromUrlInvite, COOKIE_OPTIONS);
    return response;
  };

  if (pathname === SIGNUP_PATH) {
    const hasCodeParam = params.has('ref') || params.has('code') || params.has('invite');
    const restoreParam = knownInvite && !params.has('code') && !params.has('invite')
      ? ['code', knownInvite]
      : knownRef && !params.has('ref')
        ? ['ref', knownRef]
        : null;
    if (!hasCodeParam && restoreParam) {
      const signupUrl = request.nextUrl.clone();
      signupUrl.searchParams.set(restoreParam[0], restoreParam[1]);
      return withInviteCookies(NextResponse.redirect(signupUrl));
    }
  }

  // The logout route clears the session before sending the browser to
  // /login?loggedOut=1, but a session request still in flight in another tab
  // can set the cookie again when it answers, so the login page clears it once more.
  if (pathname === LOGIN_PATH && params.get('loggedOut') === '1') {
    const response = NextResponse.next();
    clearSessionCookies(request, response);
    return withInviteCookies(response);
  }

  if (isPublic(pathname) || isPublicAsset(pathname) || pathname.startsWith('/api/auth/')) {
    return withInviteCookies(NextResponse.next());
  }

  const token = await sessionToken(request);
  if (token) return withInviteCookies(NextResponse.next());

  const loginUrl = new URL(LOGIN_PATH, request.url);
  loginUrl.searchParams.set('callbackUrl', `${pathname}${search}`);
  return withInviteCookies(NextResponse.redirect(loginUrl));
}

// The logout route clears the session before sending the browser to /login?loggedOut=1, but a
// session request still in flight in another tab sets the cookie again when it answers, so the
// logged-out page clears it once more.
export const config = {
  matcher: [
    '/((?!api/|login|signup|verify-email|forgot-password|reset-password|terms|privacy|beta|auth/logout|_next|.*\\..*).*)',
    '/api/auth/:path*',
    { source: '/login', has: [{ type: 'query', key: 'loggedOut', value: '1' }] },
    // Capture invite codes on any landing page and restore them on /signup.
    // File-like paths (including /manifest.webmanifest) are excluded by the
    // `.*\\..*` negative lookahead above.
    ...(['ref', 'code', 'invite'] as const).map((key) => ({
      source: '/((?!api/|_next|.*\\..*).*)',
      has: [{ type: 'query' as const, key }],
    })),
    '/signup',
  ],
};
