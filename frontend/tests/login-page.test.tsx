import React from 'react'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import LoginPage from '@/app/login/page'

const nav = vi.hoisted(() => {
  const push = vi.fn()
  return {
    params: new URLSearchParams(),
    push,
    router: { push, replace: vi.fn(), prefetch: vi.fn(), back: vi.fn(), refresh: vi.fn() },
  }
})

const auth = vi.hoisted(() => ({
  signIn: vi.fn(),
  status: 'unauthenticated' as 'loading' | 'authenticated' | 'unauthenticated',
  session: null as { accessToken?: string } | null,
}))

vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: () => (key: string) => key,
}))

vi.mock('next/navigation', () => ({
  useRouter: () => nav.router,
  usePathname: () => '/login',
  useSearchParams: () => nav.params,
}))

vi.mock('next-auth/react', () => ({
  useSession: () => ({ data: auth.session, status: auth.status }),
  signIn: auth.signIn,
  signOut: vi.fn(),
}))

function mockBackendStatus() {
  global.fetch = vi.fn(async () => ({
    ok: true,
    json: async () => ({ configured: true, mode: 'password' }),
  })) as unknown as typeof fetch
}

describe('login page (email + password)', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    auth.status = 'unauthenticated'
    auth.session = null
    nav.params = new URLSearchParams()
    mockBackendStatus()
  })

  it('signs in with email and password credentials', async () => {
    auth.signIn.mockResolvedValue({ ok: true, error: null })
    render(<LoginPage />)

    fireEvent.change(await screen.findByLabelText('email'), { target: { value: 'a@example.com' } })
    fireEvent.change(screen.getByLabelText('password'), { target: { value: 'correct-horse-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'title' }))

    await waitFor(() => expect(auth.signIn).toHaveBeenCalled())
    const [provider, options] = auth.signIn.mock.calls[0]
    expect(provider).toBe('credentials')
    expect(options.email).toBe('a@example.com')
    expect(options.password).toBe('correct-horse-1')
    expect(options.redirect).toBe(false)
  })

  it('shows an invalid-credentials error when sign-in fails', async () => {
    auth.signIn.mockResolvedValue({ ok: false, error: 'CredentialsSignin' })
    render(<LoginPage />)

    fireEvent.change(await screen.findByLabelText('email'), { target: { value: 'a@example.com' } })
    fireEvent.change(screen.getByLabelText('password'), { target: { value: 'wrong-password' } })
    fireEvent.click(screen.getByRole('button', { name: 'title' }))

    expect(await screen.findByText('errors.CredentialsSignin')).toBeInTheDocument()
  })

  it('redirects an already authenticated session to the callback url', async () => {
    auth.status = 'authenticated'
    auth.session = { accessToken: 'token-1' }
    nav.params = new URLSearchParams('callbackUrl=/dashboard/outfits')

    render(<LoginPage />)

    await waitFor(() => expect(nav.push).toHaveBeenCalledWith('/dashboard/outfits'))
  })

  it('links to the signup page', async () => {
    render(<LoginPage />)
    const link = await screen.findByRole('link', { name: 'createAccount' })
    expect(link).toHaveAttribute('href', '/signup')
  })
})
