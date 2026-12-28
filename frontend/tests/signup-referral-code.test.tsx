import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import SignupPage from '@/app/signup/page'
import enAuth from '@/messages/en/auth.json'
import enErrors from '@/messages/en/errors.json'
import { REFERRAL_CODE_COOKIE } from '@/lib/referral-code'

vi.unmock('next-intl')

const nav = vi.hoisted(() => ({
  params: new URLSearchParams(),
  router: { push: vi.fn(), replace: vi.fn(), prefetch: vi.fn(), back: vi.fn(), refresh: vi.fn() },
}))

vi.mock('next/navigation', () => ({
  useRouter: () => nav.router,
  usePathname: () => '/signup',
  useSearchParams: () => nav.params,
}))

vi.mock('@/lib/hooks/use-auth-config', () => ({
  useAuthConfig: () => ({ data: { beta_registration_enabled: false }, isPending: false }),
}))

function jsonResponse(ok: boolean, body: object) {
  return { ok, json: async () => body } as Response
}

function fillForm() {
  fireEvent.change(screen.getByLabelText(enAuth.email), { target: { value: 'friend@example.com' } })
  fireEvent.change(screen.getByLabelText(enAuth.password), { target: { value: 'correct-horse-1' } })
  fireEvent.change(screen.getByLabelText(enAuth.confirmPassword), {
    target: { value: 'correct-horse-1' },
  })
}

function renderPage() {
  return render(
    <NextIntlClientProvider locale="en" messages={{ auth: enAuth, errors: enErrors }}>
      <SignupPage />
    </NextIntlClientProvider>,
  )
}

describe('signup referral code', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    window.localStorage.clear()
    window.sessionStorage.clear()
    document.cookie = `${REFERRAL_CODE_COOKIE}=; path=/; max-age=0`
    nav.params = new URLSearchParams('ref=ABC12345')
    global.fetch = vi.fn(async () => jsonResponse(true, { verification_required: true })) as unknown as typeof fetch
  })

  it('automatically shows the code from an invite link and submits it', async () => {
    renderPage()

    const field = await screen.findByLabelText(enAuth.referralCode)
    expect(field).toHaveValue('ABC12345')
    expect(screen.getByText(enAuth.referralCodeApplied)).toBeInTheDocument()

    fillForm()
    fireEvent.click(screen.getByRole('button', { name: enAuth.createAccount }))

    expect(await screen.findByText(enAuth.checkYourInbox)).toBeInTheDocument()
    const registerCall = vi.mocked(global.fetch).mock.calls
      .map(([input, init]) => ({ url: String(input), body: JSON.parse(String(init?.body ?? '{}')) }))
      .find(({ url }) => url.includes('/auth/register'))
    expect(registerCall?.body.referral_code).toBe('ABC12345')
    expect(window.sessionStorage.getItem('wearmix:ref')).toBeNull()
    expect(document.cookie).not.toContain(REFERRAL_CODE_COOKIE)
  }, 15000)

  it('restores the code from storage/cookie when arriving without ?ref', async () => {
    nav.params = new URLSearchParams()
    window.sessionStorage.setItem('wearmix:ref', 'XYZ98765')
    document.cookie = `${REFERRAL_CODE_COOKIE}=XYZ98765; path=/`

    renderPage()

    expect(await screen.findByLabelText(enAuth.referralCode)).toHaveValue('XYZ98765')
    fillForm()
    fireEvent.click(screen.getByRole('button', { name: enAuth.createAccount }))

    await waitFor(() =>
      expect(
        vi.mocked(global.fetch).mock.calls.some(([input, init]) =>
          String(input).includes('/auth/register')
          && JSON.parse(String(init?.body ?? '{}')).referral_code === 'XYZ98765'
        ),
      ).toBe(true),
    )
  }, 15000)

  it('omits referral_code when the user removes the code', async () => {
    renderPage()

    const field = await screen.findByLabelText(enAuth.referralCode)
    expect(field).toHaveValue('ABC12345')
    fireEvent.click(screen.getByRole('button', { name: enAuth.removeReferralCode }))
    expect(screen.queryByLabelText(enAuth.referralCode)).toBeNull()

    fillForm()
    fireEvent.click(screen.getByRole('button', { name: enAuth.createAccount }))

    await waitFor(() =>
      expect(
        vi.mocked(global.fetch).mock.calls.some(([input, init]) =>
          String(input).includes('/auth/register')
          && !('referral_code' in JSON.parse(String(init?.body ?? '{}')))
        ),
      ).toBe(true),
    )
  }, 15000)
})
