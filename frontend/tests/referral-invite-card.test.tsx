import React from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import { describe, expect, it, vi } from 'vitest'
import { ReferralInviteCard } from '@/components/referral-invite-card'
import enCommon from '@/messages/en/common.json'
import enSettings from '@/messages/en/settings.json'

vi.unmock('next-intl')

vi.mock('@/lib/api', () => ({
  api: {
    get: vi.fn(async () => ({
      code: 'ABC12345',
      link: 'http://localhost:3000/signup?ref=ABC12345',
      friends_invited: 2,
      ai_uses_used: 3,
      ai_uses_allowance: 11,
      ai_uses_remaining: 8,
    })),
  },
}))

function wrapper({ children }: { children: React.ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <NextIntlClientProvider locale="en" messages={{ settings: enSettings, common: enCommon }}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  )
}

describe('ReferralInviteCard', () => {
  it('renders the translated title (not the raw i18n key)', async () => {
    render(<ReferralInviteCard />, { wrapper })
    expect(await screen.findByText(enSettings.referral.title)).toBeInTheDocument()
    expect(screen.queryByText('settings.referral.title')).not.toBeInTheDocument()
  })

  it('shows the referral link and usage stats', async () => {
    render(<ReferralInviteCard />, { wrapper })
    await waitFor(() =>
      expect(screen.getByDisplayValue('http://localhost:3000/signup?ref=ABC12345')).toBeInTheDocument(),
    )
    expect(screen.getByText(/Friends invited: 2/)).toBeInTheDocument()
  })
})
