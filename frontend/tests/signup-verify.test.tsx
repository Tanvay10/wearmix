import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import SignupPage from '@/app/signup/page'
import VerifyEmailPage from '@/app/verify-email/page'

const nav = vi.hoisted(() => ({
  params: new URLSearchParams(),
  router: { push: vi.fn(), replace: vi.fn(), prefetch: vi.fn(), back: vi.fn(), refresh: vi.fn() },
}))

const auth = vi.hoisted(() => ({
  status: 'unauthenticated' as 'unauthenticated' | 'authenticated' | 'loading',
  session: null as { accessToken?: string } | null,
  betaEnabled: true,
}))

vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: () => (key: string, values?: Record<string, unknown>) =>
    values?.email ? `${key}:${String(values.email)}` : key,
}))

vi.mock('next/navigation', () => ({
  useRouter: () => nav.router,
  usePathname: () => '/signup',
  useSearchParams: () => nav.params,
}))

vi.mock('next-auth/react', () => ({
  useSession: () => ({ data: auth.session, status: auth.status }),
  signIn: vi.fn(),
  signOut: vi.fn(),
}))

vi.mock('@/lib/hooks/use-auth-config', () => ({
  useAuthConfig: () => ({
    data: { beta_registration_enabled: auth.betaEnabled },
    isPending: false,
  }),
}))

function jsonResponse(ok: boolean, body: object) {
  return { ok, json: async () => body } as Response
}

describe('signup page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.status = 'unauthenticated'
    auth.session = null
    auth.betaEnabled = true
    nav.params = new URLSearchParams('code=INVITE-123&email=a@example.com')
    global.fetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input)
      if (url.includes('/auth/register')) return jsonResponse(true, { verification_required: true })
      if (url.includes('/beta/claim')) return jsonResponse(true, { status: 'registration_ready' })
      if (url.includes('/auth/resend-verification')) return jsonResponse(true, { sent: true })
      return jsonResponse(true, {})
    }) as unknown as typeof fetch
  })

  it('prefills the invite code and email from the URL', async () => {
    render(<SignupPage />)
    expect(await screen.findByDisplayValue('INVITE-123')).toBeInTheDocument()
    expect(screen.getByLabelText('email')).toHaveValue('a@example.com')
  })

  it('claims the invitation, registers, and shows the check-your-inbox state', async () => {
    render(<SignupPage />)
    fireEvent.change(await screen.findByLabelText('email'), { target: { value: 'a@example.com' } })
    fireEvent.change(screen.getByLabelText('password'), { target: { value: 'correct-horse-1' } })
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'correct-horse-1' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'createAccount' }))

    expect(await screen.findByText('checkYourInbox')).toBeInTheDocument()
    const calls = vi.mocked(global.fetch).mock.calls.map(([input]) => String(input))
    expect(calls.some((url) => url.includes('/beta/claim'))).toBe(true)
    expect(calls.some((url) => url.includes('/auth/register'))).toBe(true)
  })

  it('rejects mismatched passwords without calling the API', async () => {
    render(<SignupPage />)
    fireEvent.change(await screen.findByLabelText('email'), { target: { value: 'a@example.com' } })
    fireEvent.change(screen.getByLabelText('password'), { target: { value: 'correct-horse-1' } })
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'different-1' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'createAccount' }))

    expect(await screen.findByText('passwordMismatch')).toBeInTheDocument()
    expect(vi.mocked(global.fetch)).not.toHaveBeenCalled()
  })
})

describe('verify-email page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    nav.params = new URLSearchParams('token=good-token')
  })

  it('shows success when the backend redeems the token', async () => {
    global.fetch = vi.fn(async () =>
      jsonResponse(true, { verified: true, email: 'a@example.com' }),
    ) as unknown as typeof fetch
    render(<VerifyEmailPage />)
    expect(await screen.findByText('verifyEmailSuccess')).toBeInTheDocument()
  })

  it('shows the invalid message when the token is rejected', async () => {
    global.fetch = vi.fn(async () =>
      jsonResponse(false, { error_code: 'INVALID_VERIFICATION_TOKEN' }),
    ) as unknown as typeof fetch
    render(<VerifyEmailPage />)
    expect(await screen.findByText('verifyEmailInvalid')).toBeInTheDocument()
  })

  it('shows the expired message for an expired token', async () => {
    global.fetch = vi.fn(async () =>
      jsonResponse(false, { error_code: 'VERIFICATION_TOKEN_EXPIRED' }),
    ) as unknown as typeof fetch
    render(<VerifyEmailPage />)
    await waitFor(() => expect(screen.getByText('verifyEmailExpired')).toBeInTheDocument())
  })
})

import ForgotPasswordPage from '@/app/forgot-password/page'
import ResetPasswordPage from '@/app/reset-password/page'

describe('forgot password page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    global.fetch = vi.fn(async () => jsonResponse(true, { sent: true })) as unknown as typeof fetch
  })

  it('always shows the generic sent message after submit', async () => {
    render(<ForgotPasswordPage />)
    fireEvent.change(await screen.findByLabelText('email'), {
      target: { value: 'a@example.com' },
    })
    fireEvent.click(screen.getByRole('button', { name: /sendResetLink/ }))
    expect(await screen.findByText('resetEmailSent')).toBeInTheDocument()
  })
})

describe('reset password page', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    nav.params = new URLSearchParams('token=reset-token')
  })

  it('resets the password and shows success', async () => {
    global.fetch = vi.fn(async () => jsonResponse(true, { reset: true })) as unknown as typeof fetch
    render(<ResetPasswordPage />)
    fireEvent.change(await screen.findByLabelText('newPassword'), {
      target: { value: 'brand-new-password-2' },
    })
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'brand-new-password-2' },
    })
    fireEvent.click(screen.getByRole('button', { name: /resetPasswordButton/ }))
    expect(await screen.findByText('resetSuccess')).toBeInTheDocument()
  })

  it('shows the expired message for an expired token', async () => {
    global.fetch = vi.fn(async () =>
      jsonResponse(false, { error_code: 'RESET_TOKEN_EXPIRED' }),
    ) as unknown as typeof fetch
    render(<ResetPasswordPage />)
    fireEvent.change(await screen.findByLabelText('newPassword'), {
      target: { value: 'brand-new-password-2' },
    })
    fireEvent.change(screen.getByLabelText('confirmPassword'), {
      target: { value: 'brand-new-password-2' },
    })
    fireEvent.click(screen.getByRole('button', { name: /resetPasswordButton/ }))
    expect(await screen.findByText('resetExpired')).toBeInTheDocument()
  })

  it('toggles password visibility with the eye buttons', async () => {
    global.fetch = vi.fn(async () => jsonResponse(true, { reset: true })) as unknown as typeof fetch
    render(<ResetPasswordPage />)
    const password = await screen.findByLabelText('newPassword')
    const confirm = screen.getByLabelText('confirmPassword')
    expect(password).toHaveAttribute('type', 'password')

    fireEvent.change(password, { target: { value: 'brand-new-password-2' } })
    fireEvent.click(screen.getAllByRole('button', { name: 'showPassword' })[0])
    expect(password).toHaveAttribute('type', 'text')
    expect(confirm).toHaveAttribute('type', 'password')

    fireEvent.click(screen.getByRole('button', { name: 'hidePassword' }))
    expect(password).toHaveAttribute('type', 'password')
  })
})
