import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import ScanPage from '@/app/dashboard/scan/page';
import DiscoverPage from '@/app/dashboard/discover/page';

vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: (namespace?: string) => (key: string) =>
    namespace ? `${namespace}.${key}` : key,
}));

let garmentParam = '';

vi.mock('next/navigation', () => ({
  useSearchParams: () => new URLSearchParams(garmentParam ? `garmentId=${garmentParam}` : ''),
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
}));

vi.mock('@/lib/hooks/use-items', () => ({
  useItems: () => ({
    data: {
      items: [
        {
          id: 'g1',
          type: 'shirt',
          name: 'Blue Shirt',
          status: 'ready',
          thumbnail_url: '/g1-thumb.jpg',
          medium_url: '/g1.jpg',
          image_url: '/g1.jpg',
        },
      ],
      total: 1,
    },
    isLoading: false,
    error: null,
  }),
}));

vi.mock('@/lib/hooks/use-shopping', () => ({
  useSimilarProducts: () => ({
    data: { configured: false, products: [] },
    isLoading: false,
  }),
  useOutfitScanHistory: () => ({ data: [] }),
}));

vi.mock('@/components/scan-outfit-dialog', () => ({
  ScanOutfitDialog: () => null,
}));

describe('scan page', () => {
  it('offers the outfit scan entry point', () => {
    render(<ScanPage />);
    expect(screen.getByText('dashboard.scan.title')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /scanButton/ })).toBeInTheDocument();
  });
});

describe('discover page', () => {
  it('shows the not-configured state for a preselected garment', () => {
    garmentParam = 'g1';
    render(<DiscoverPage />);
    expect(screen.getByText('dashboard.discover.title')).toBeInTheDocument();
    expect(screen.getByText('dashboard.discover.notConfigured')).toBeInTheDocument();
    garmentParam = '';
  });
});
