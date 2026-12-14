import type { NextAuthOptions } from 'next-auth';
import CredentialsProvider from 'next-auth/providers/credentials';
import { API_BASE_PATH } from '@/lib/api';

function backendUrl() {
  return process.env.BACKEND_URL || process.env.NEXT_PUBLIC_API_URL || 'http://backend:8000';
}

// Undici waits 300 s for response headers, so a backend that accepts the connection and never
// answers would leave the login page on "Signing in" for five minutes without this bound.
export const SYNC_TIMEOUT_MS = 15_000;

/**
 * The only sign-in method: email + password verified by the backend
 * (`POST /auth/login`), which returns the API access token directly.
 */
const EmailPasswordProvider = CredentialsProvider({
  id: 'credentials',
  name: 'Email',
  credentials: {
    email: { label: 'Email', type: 'email' },
    password: { label: 'Password', type: 'password' },
  },
  async authorize(credentials) {
    if (!credentials?.email || !credentials?.password) {
      return null;
    }
    let response: Response;
    try {
      response = await fetch(`${backendUrl()}${API_BASE_PATH}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: credentials.email, password: credentials.password }),
        signal: AbortSignal.timeout(SYNC_TIMEOUT_MS),
      });
    } catch (error) {
      console.error('Login request to backend failed:', error);
      return null;
    }
    if (!response.ok) {
      // Surface the one sign-in failure the login page can act on (resend the
      // verification email) instead of collapsing it into a generic error.
      const body = await response.json().catch(() => null);
      if (body?.error_code === 'EMAIL_NOT_VERIFIED') {
        throw new Error('EMAIL_NOT_VERIFIED');
      }
      return null;
    }
    const data = await response.json().catch(() => null);
    if (!data?.access_token) {
      return null;
    }
    return {
      id: data.id,
      email: data.email,
      name: data.display_name,
      accessToken: data.access_token,
      backendUserId: data.id,
      isNewUser: data.is_new_user,
      onboardingCompleted: data.onboarding_completed,
    };
  },
});

export const authOptions: NextAuthOptions = {
  providers: [EmailPasswordProvider],
  callbacks: {
    async jwt({ token, user, trigger }) {
      const apiUrl = backendUrl();

      // Session update triggered - refresh user data from backend
      if (trigger === 'update' && token.accessToken) {
        try {
          const response = await fetch(`${apiUrl}${API_BASE_PATH}/users/me`, {
            headers: {
              Authorization: `Bearer ${token.accessToken}`,
            },
          });

          if (response.ok) {
            const userData = await response.json();
            return {
              ...token,
              onboardingCompleted: userData.onboarding_completed,
            };
          }
        } catch (error) {
          console.error('Failed to refresh user data:', error);
        }
        return token;
      }

      // Initial sign in: authorize() already verified credentials with the backend
      // and returned its access token.
      if (user) {
        return {
          ...token,
          sub: user.id,
          accessToken: user.accessToken,
          backendUserId: user.backendUserId,
          isNewUser: user.isNewUser,
          onboardingCompleted: user.onboardingCompleted,
        };
      }
      return token;
    },
    async session({ session, token }) {
      return {
        ...session,
        user: {
          ...session.user,
          id: token.sub,
        },
        accessToken: token.accessToken,
        isNewUser: token.isNewUser,
        onboardingCompleted: token.onboardingCompleted,
      };
    },
  },
  pages: {
    signIn: '/login',
    error: '/login',
  },
  session: {
    strategy: 'jwt',
  },
  secret: process.env.NEXTAUTH_SECRET,
};
