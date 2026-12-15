import React from 'react'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import BeforeBuyPage from '@/app/dashboard/before-buy/page'

vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: (namespace?: string) => (key: string) =>
    namespace ? `${namespace}.${key}` : key,
}))

describe('before-buy coming soon', () => {
  it('shows the locked teaser instead of the working tool', () => {
    render(<BeforeBuyPage />)
    expect(screen.getByText('dashboard.beforeBuyComingSoon.title')).toBeInTheDocument()
    expect(screen.getByText('dashboard.beforeBuyComingSoon.description')).toBeInTheDocument()
    expect(screen.getByText('dashboard.beforeBuyComingSoon.bullet4')).toBeInTheDocument()
    // No functional controls are exposed while locked.
    expect(document.querySelector('input[type="file"]')).toBeNull()
    expect(screen.queryByRole('button', { name: /Try on/i })).toBeNull()
    expect(screen.getByRole('link', { name: 'dashboard.beforeBuyComingSoon.cta' })).toHaveAttribute(
      'href',
      '/dashboard',
    )
  })
})
