import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import { describe, expect, it, vi } from 'vitest'
import { InviteShareControls } from '@/components/invite-share-controls'
import { ReferralCard } from '@/components/referral-card'
import enCommon from '@/messages/en/common.json'
import enDashboard from '@/messages/en/dashboard.json'
import enSettings from '@/messages/en/settings.json'

vi.unmock('next-intl')

vi.mock('@/lib/hooks/use-scan-credits', () => ({
  useReferralStats: () => ({
    data: {
      code: 'ABC12345',
      link: 'https://wearmix.vercel.app/signup?ref=ABC12345',
      monthly_limit: 7,
      successful_this_month: 1,
      total_scans_earned: 2,
      history: [],
    },
    isLoading: false,
  }),
}))

const link = 'https://wearmix.vercel.app/signup?ref=ABC12345'
const expectedMessage = enSettings.referral.shareText.replace('{link}', link)
const expectedText = expectedMessage.replace(link, '').trim()

function wrapper({ children }: { children: React.ReactNode }) {
  return (
    <NextIntlClientProvider
      locale="en"
      messages={{ settings: enSettings, common: enCommon, dashboard: enDashboard }}
    >
      {children}
    </NextIntlClientProvider>
  )
}

describe('InviteShareControls', () => {
  it('prefills every share channel with the default invite message and link', () => {
    render(<InviteShareControls link={link} />, { wrapper })

    fireEvent.click(screen.getByRole('button', { name: enSettings.referral.share }))

    const whatsapp = screen.getByRole('link', { name: 'WhatsApp' })
    expect(new URL(whatsapp.getAttribute('href')!).searchParams.get('text')).toBe(expectedMessage)

    const telegram = screen.getByRole('link', { name: 'Telegram' })
    expect(new URL(telegram.getAttribute('href')!).searchParams.get('text')).toBe(expectedText)
    expect(new URL(telegram.getAttribute('href')!).searchParams.get('url')).toBe(link)

    const x = screen.getByRole('link', { name: 'X' })
    expect(new URL(x.getAttribute('href')!).searchParams.get('text')).toBe(expectedText)
    expect(new URL(x.getAttribute('href')!).searchParams.get('url')).toBe(link)

    const facebook = screen.getByRole('link', { name: 'Facebook' })
    expect(new URL(facebook.getAttribute('href')!).searchParams.get('u')).toBe(link)
    expect(new URL(facebook.getAttribute('href')!).searchParams.get('quote')).toBe(expectedText)

    const email = screen.getByRole('link', { name: 'Email' })
    expect(email.getAttribute('href')).toContain(encodeURIComponent(expectedMessage))

    const sms = screen.getByRole('link', { name: 'SMS' })
    expect(sms.getAttribute('href')).toContain(encodeURIComponent(expectedMessage))
  }, 15000)

  it('passes both invite text and link to the native share sheet', async () => {
    const share = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'share', { value: share, configurable: true })

    render(<InviteShareControls link={link} />, { wrapper })
    fireEvent.click(screen.getByRole('button', { name: enSettings.referral.share }))

    expect(share).toHaveBeenCalledWith({
      title: 'Wearmix',
      text: expectedText,
      url: link,
    })
    delete (navigator as { share?: unknown }).share
  }, 15000)

  it('copies the full invite message when requested', async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true })

    render(<InviteShareControls link={link} />, { wrapper })
    fireEvent.click(screen.getByRole('button', { name: enSettings.referral.share }))
    fireEvent.click(screen.getByRole('button', { name: enSettings.referral.copyMessage }))

    await waitFor(() => expect(writeText).toHaveBeenCalledWith(expectedMessage))
  }, 15000)
})

describe('dashboard ReferralCard', () => {
  it('uses the shared invite message controls', () => {
    render(<ReferralCard />, { wrapper })

    expect(screen.getByDisplayValue(link)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: enSettings.referral.share }))
    expect(screen.getByRole('link', { name: 'WhatsApp' }).getAttribute('href')).toContain(
      encodeURIComponent(expectedMessage),
    )
  }, 15000)
})
