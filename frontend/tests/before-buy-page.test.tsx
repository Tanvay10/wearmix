import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import BeforeBuyPage from '@/app/dashboard/before-buy/page';

vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: (namespace?: string) => (key: string) =>
    namespace ? `${namespace}.${key}` : key,
}));

vi.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(''),
}));

vi.mock('@/lib/hooks/use-items', () => ({
  useItems: () => ({ data: { items: [], total: 0 }, isLoading: false, error: null }),
}));

vi.mock('@/lib/hooks/use-tryon', () => {
  const mutation = { mutateAsync: vi.fn(), isPending: false };
  return {
    useTryOnHistory: () => ({ data: [] }),
    useUploadTryonPhoto: () => mutation,
    useCreateTryOn: () => mutation,
    useDeleteTryOnJob: () => mutation,
    useSaveTryOnResult: () => mutation,
  };
});

vi.mock('next-auth/react', () => ({
  useSession: () => ({ data: { user: { name: 'Test' } }, status: 'authenticated' }),
}));

describe('before-buy virtual try-on page', () => {
  it('renders the working tool (not the locked teaser)', () => {
    render(<BeforeBuyPage />);
    expect(screen.getByText('dashboard.beforeBuy.title')).toBeInTheDocument();
    expect(screen.getByText('dashboard.beforeBuy.personTitle')).toBeInTheDocument();
    expect(screen.getByText('dashboard.beforeBuy.garmentTitle')).toBeInTheDocument();
    // Functional controls exist: two photo uploads + consent + try button.
    expect(document.querySelectorAll('input[type="file"]').length).toBe(2);
    expect(screen.getByRole('checkbox')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /tryOn/ })).toBeDisabled();
    expect(screen.queryByText('dashboard.beforeBuy.providerDisabled')).toBeNull();
  });
});
