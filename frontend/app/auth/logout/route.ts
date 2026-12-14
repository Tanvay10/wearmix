import { NextResponse, type NextRequest } from 'next/server';
import { clearSessionCookies } from '@/lib/session-cookies';

// loggedOut=1 stops any stale tab from quietly restoring the session.
export async function GET(request: NextRequest) {
  const appUrl = process.env.NEXTAUTH_URL?.replace(/\/+$/, '') || request.nextUrl.origin;
  const response = NextResponse.redirect(`${appUrl}/login?loggedOut=1`, 302);
  clearSessionCookies(request, response);
  return response;
}
