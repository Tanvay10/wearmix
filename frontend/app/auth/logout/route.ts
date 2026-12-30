import { NextResponse, type NextRequest } from 'next/server';
import { clearSessionCookies } from '@/lib/session-cookies';

// loggedOut=1 stops any stale tab from quietly restoring the session.
export async function GET(request: NextRequest) {
  const appUrl = process.env.NEXTAUTH_URL?.replace(/\/+$/, '') || request.nextUrl.origin;
  const loggedOutUrl = `${appUrl}/login?loggedOut=1`;

  // Precedence: a configured proxy logout URL wins verbatim, then TinyAuth,
  // then the OIDC end-session endpoint; otherwise go straight to login.
  let target = loggedOutUrl;
  const forwardAuthLogoutUrl = process.env.FORWARD_AUTH_LOGOUT_URL;
  const tinyAuthUrl = process.env.TINYAUTH_URL;
  const oidcEndSessionUrl = process.env.OIDC_END_SESSION_URL;
  if (forwardAuthLogoutUrl) {
    target = forwardAuthLogoutUrl;
  } else if (tinyAuthUrl) {
    const url = new URL(`${tinyAuthUrl.replace(/\/+$/, '')}/logout`);
    url.searchParams.set('redirect_uri', loggedOutUrl);
    target = url.toString();
  } else if (oidcEndSessionUrl) {
    const url = new URL(oidcEndSessionUrl);
    url.searchParams.set('post_logout_redirect_uri', loggedOutUrl);
    target = url.toString();
  }

  const response = NextResponse.redirect(target, 302);
  clearSessionCookies(request, response);
  return response;
}
