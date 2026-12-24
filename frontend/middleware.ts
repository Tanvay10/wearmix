import { NextResponse, type NextRequest } from 'next/server';
import { getToken, type JWT } from 'next-auth/jwt';
import { clearSessionCookies, sessionCookie } from '@/lib/session-cookies';

const LOGIN_PATH = '/login';
const SIGNUP_PATH = '/signup';
const PUBLIC_PATHS = [LOGIN_PATH, SIGNUP_PATH, '/beta', '/verify-email', '/forgot-password', '/reset-password', '/terms', '/privacy', '/about', '/features', '/style-guides', '/'];

function isPublic(pathname: string): boolean {
  return PUBLIC_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

function sessionToken(request: NextRequest): Promise<JWT | null> {
  const { name, secure } = sessionCookie();
  return getToken({ req: request, cookieName: name, secureCookie: secure });
}

export async function middleware(request: NextRequest) {
  const { pathname, search } = request.nextUrl;

  // The logout route clears the session before sending the browser to
  // /login?loggedOut=1, but a session request still in flight in another tab
  // can set the cookie again when it answers, so the login page clears it once more.
  if (pathname === LOGIN_PATH && request.nextUrl.searchParams.get('loggedOut') === '1') {
    const response = NextResponse.next();
    clearSessionCookies(request, response);
    return response;
  }

  if (isPublic(pathname) || pathname.startsWith('/api/auth/')) {
    return NextResponse.next();
  }

  const token = await sessionToken(request);
  if (token) return NextResponse.next();

  const loginUrl = new URL(LOGIN_PATH, request.url);
  loginUrl.searchParams.set('callbackUrl', `${pathname}${search}`);
  return NextResponse.redirect(loginUrl);
}

// The logout route clears the session before sending the browser to /login?loggedOut=1, but a
// session request still in flight in another tab sets the cookie again when it answers, so the
// logged-out page clears it once more.
export const config = {
  matcher: [
    '/((?!api/|login|signup|verify-email|forgot-password|reset-password|terms|privacy|beta|auth/logout|_next|.*\\..*).*)',
    '/api/auth/:path*',
    { source: '/login', has: [{ type: 'query', key: 'loggedOut', value: '1' }] },
  ],
};
