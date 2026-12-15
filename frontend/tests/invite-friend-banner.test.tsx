import React from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import { describe, expect, it, vi } from 'vitest'
import { InviteFriendBanner } from '@/components/invite-friend-banner'
import enCommon from '@/messages/en/common.json'
import enDashboard from '@/messages/en/dashboard.json'
import enSettings from '@/messages/en/settings.json'

vi.unmock('next-intl')

const referral = vi.hoisted(() => ({
  current: {
    code: 'ABC12345',
    link: 'http://localhost:3000/signup?ref=ABC12345',
    friends_invited: 0,
    ai_uses_used: 1,
    ai_uses_allowance: 1,
    ai_uses_remaining: 0,
    unlimited: false,
  },
}))

vi.mock('@/lib/api', () => ({
  api: { get: vi.fn(async () => referral.current) },
}))

function wrapper({ children }: { children: React.ReactNode }) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <NextIntlClientProvider locale="en" messages={{ dashboard: enDashboard, common: enCommon, settings: enSettings }}>
      <QueryClientProvider client={client}>{children}</QueryClientProvider>
    </NextIntlClientProvider>
  )
}

describe('InviteFriendBanner', () => {
  it('shows the unlock-all-features banner before any friend joins', async () => {
    referral.current = { ...referral.current, friends_invited: 0, unlimited: false }
    render(<InviteFriendBanner />, { wrapper })
    expect(await screen.findByText(enDashboard.inviteBanner.title)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: new RegExp(enDashboard.inviteBanner.cta) }))
    // The invite UI opens as a modal on the dashboard, with the referral link.
    expect(await screen.findByDisplayValue('http://localhost:3000/signup?ref=ABC12345')).toBeInTheDocument()
  })

  it('hides itself once a friend has joined', async () => {
    referral.current = { ...referral.current, friends_invited: 1, unlimited: true }
    const { container } = render(<InviteFriendBanner />, { wrapper })
    expect(container.textContent).not.toContain(enDashboard.inviteBanner.title)
  })
})
