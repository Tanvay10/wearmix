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
  // An undecodable bearer/cookie value must read as "no session", never throw.
  return getToken({ req: request, cookieName: name, secureCookie: secure }).catch(() => null);
}

// Node exposes header values as Latin-1, so a UTF-8 Remote-User arrives as
// mojibake. Recover the original bytes when they decode as UTF-8.
function proxyUserFromHeader(request: NextRequest): string | null {
  const raw = request.headers.get('remote-user');
  if (!raw) return null;
  try {
    const bytes = Uint8Array.from(raw, (c) => c.charCodeAt(0) & 0xff);
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
  } catch {
    return raw;
  }
}

// NextAuth reads its action from the first segment after /api/auth and decodes it.
function authAction(pathname: string): string | null {
  if (!pathname.startsWith('/api/auth/')) return null;
  const first = pathname.slice('/api/auth/'.length).split('/')[0];
  try {
    return decodeURIComponent(first);
  } catch {
    return first;
  }
}

const COOKIE_OPTIONS = { path: '/', sameSite: 'lax' as const, maxAge: 60 * 60 * 24 * 30 };

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const params = request.nextUrl.searchParams;

  // Defense in depth: never let auth handling touch static assets, API
  // routes, or the PWA manifest/icons. The config matcher below normally
  // keeps middleware off these paths entirely, but if it ever falls back
  // to match-all (see config comment), this guard prevents redirecting
  // JS/CSS chunks to /login — which blanks every page ("Unexpected token
  // '<'" when the browser tries to execute login HTML as a script).
  if (
    pathname.startsWith('/_next/')
    // /api/auth/* is exempt: the forward-auth checks below must run there.
    || (pathname.startsWith('/api/') && !pathname.startsWith('/api/auth/'))
    || /\.[a-z0-9]+$/i.test(pathname)
  ) {
    return NextResponse.next();
  }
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

  if (isPublic(pathname) || isPublicAsset(pathname)) {
    return withInviteCookies(NextResponse.next());
  }

  // Forward-auth user switch: a session created by the auth proxy carries the
  // proxy user it was issued for. When the proxy now reports a different user
  // (or the request did not come through the trusted proxy at all), the old
  // session must end instead of letting the previous user keep browsing.
  const isAuthRoute = pathname.startsWith('/api/auth/');
  const token = await sessionToken(request);
  const remoteUser = proxyUserFromHeader(request);
  const proxySecret = process.env.FORWARD_AUTH_SECRET;
  const trustedProxy =
    !!proxySecret && request.headers.get('x-forward-auth-secret') === proxySecret;
  const claim = token?.proxyUser;
  const proxyUserClaim = typeof claim === 'string' && claim ? claim : null;

  let endSession: 'forward-auth' | 'proxy-user-switch' | null = null;
  if (token) {
    if (proxyUserClaim) {
      if (!(trustedProxy && remoteUser === proxyUserClaim)) endSession = 'forward-auth';
    } else if (trustedProxy && remoteUser) {
      // An OIDC/dev session behind a trusted proxy is a misconfiguration
      // (only one side has the secret), unlike a normal user switch.
      endSession = 'proxy-user-switch';
    }
  }

  if (endSession) {
    if (endSession === 'proxy-user-switch') {
      console.warn(
        'Forward-auth proxy user does not match the existing non-proxy session; ending it. Check FORWARD_AUTH_SECRET on both the proxy and the frontend.',
      );
    }
    if (authAction(pathname) === 'session') {
      // Answer with no session (and clear it) so an in-flight poll in another
      // tab cannot resurrect the previous user's cookie.
      const response = NextResponse.json({});
      clearSessionCookies(request, response);
      return withInviteCookies(response);
    }
    if (isAuthRoute) {
      // Callback/csrf/sessions pass through so the new proxy user can sign in.
      return withInviteCookies(NextResponse.next());
    }
    const loginUrl = new URL(LOGIN_PATH, request.url);
    loginUrl.searchParams.set('callbackUrl', `${pathname}${search}`);
    const response = NextResponse.redirect(loginUrl);
    clearSessionCookies(request, response);
    return withInviteCookies(response);
  }

  // Signed-in requests pass; auth routes always pass (NextAuth handles them);
  // a request behind an auth proxy with no session yet passes so the
  // forward-auth callback can establish one from the proxy headers.
  if (token || isAuthRoute || remoteUser) {
    return withInviteCookies(NextResponse.next());
  }

  const loginUrl = new URL(LOGIN_PATH, request.url);
  loginUrl.searchParams.set('callbackUrl', `${pathname}${search}`);
  return withInviteCookies(NextResponse.redirect(loginUrl));
}

// The logout route clears the session before sending the browser to /login?loggedOut=1, but a
// session request still in flight in another tab sets the cookie again when it answers, so the
// logged-out page clears it once more.
//
// IMPORTANT: this object must be a plain literal. Next extracts `config` at
// build time with a static AST evaluator (extractExportedConstValue) that
// cannot evaluate computed values such as `...arr.map(...)` spreads. When
// extraction fails it silently falls back to a single `/:path*` matcher,
// so middleware runs on EVERY path — including /_next/static chunks — and
// unauthenticated asset requests get 307'd to /login, blanking the app.
// Keep every matcher a literal string/object here; never spread or map.
export const config = {
  matcher: [
    '/((?!api|_next/static|_next/image|favicon.ico|login|signup|verify-email|forgot-password|reset-password|terms|privacy|about|features|style-guides|beta|auth/logout|.*\\..*).*)',
    '/api/auth/:path*',
    { source: '/login', has: [{ type: 'query', key: 'loggedOut', value: '1' }] },
    // Capture invite codes on any landing page and restore them on /signup.
    { source: '/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)', has: [{ type: 'query', key: 'ref' }] },
    { source: '/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)', has: [{ type: 'query', key: 'code' }] },
    { source: '/((?!api|_next/static|_next/image|favicon.ico|.*\\..*).*)', has: [{ type: 'query', key: 'invite' }] },
    '/signup',
  ],
};
