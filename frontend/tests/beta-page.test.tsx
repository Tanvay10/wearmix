import React from 'react'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi, beforeEach } from 'vitest'
import BetaWelcomePage from '@/app/beta/page'

const nav = vi.hoisted(() => ({
  params: new URLSearchParams(),
  router: { push: vi.fn() },
}))

vi.mock('next/navigation', () => ({
  useRouter: () => nav.router,
  useSearchParams: () => nav.params,
}))

describe('beta invite prefill', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    window.history.replaceState(null, '', '/beta')
  })

  it('prefills the code from the ?code= query param (WhatsApp-safe links)', () => {
    nav.params = new URLSearchParams('code=ABC123DEF456')
    render(<BetaWelcomePage />)
    expect(screen.getByLabelText('Invitation code')).toHaveValue('ABC123DEF456')
    expect(screen.getAllByAltText('Wearmix')).toHaveLength(2)
  })

  it('still accepts legacy #fragment links', () => {
    nav.params = new URLSearchParams()
    window.history.replaceState(null, '', '/beta#LEGACYCODE99')
    render(<BetaWelcomePage />)
    expect(screen.getByLabelText('Invitation code')).toHaveValue('LEGACYCODE99')
  })
})
