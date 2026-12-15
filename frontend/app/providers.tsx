'use client';

import { QueryClientProvider } from '@tanstack/react-query';
import { SessionProvider } from 'next-auth/react';
import { useEffect, useRef, useState } from 'react';
import { Toaster } from 'sonner';
import { ThemeProvider } from '@/components/theme-provider';
import { AuthProvider } from '@/components/auth-provider';
import { ProfileLocaleSync } from '@/components/profile-locale-sync';
import { useDescribeError } from '@/lib/errors';
import { createQueryClient } from '@/lib/query-client';

export function Providers({ children }: { children: React.ReactNode }) {
  const describe = useDescribeError();
  const describeRef = useRef(describe);
  useEffect(() => {
    describeRef.current = describe;
  }, [describe]);
  const [queryClient] = useState(() =>
    createQueryClient((error) => describeRef.current(error))
  );
  // Sonner's <style> carries per-render random class hashes, so rendering it
  // on the server never matches the client's copy (hydration text mismatch).
  // Mount it only after hydration; toasts fired meanwhile are queued by sonner.
  const [toasterMounted, setToasterMounted] = useState(false);
  useEffect(() => {
    setToasterMounted(true);
  }, []);

  return (
    <SessionProvider>
      <AuthProvider>
        <QueryClientProvider client={queryClient}>
          <ProfileLocaleSync />
          <ThemeProvider
            attribute="class"
            defaultTheme="system"
            enableSystem
            disableTransitionOnChange
          >
            {children}
            {toasterMounted && <Toaster richColors position="top-center" />}
          </ThemeProvider>
        </QueryClientProvider>
      </AuthProvider>
    </SessionProvider>
  );
}
