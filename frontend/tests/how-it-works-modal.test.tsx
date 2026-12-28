import { fireEvent, render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import enDashboard from '@/messages/en/dashboard.json'
import enNav from '@/messages/en/nav.json'
import { HowItWorksProvider, useTutorial } from '@/components/how-it-works-modal'

vi.mock('next-intl', () => ({
  useTranslations: (namespace?: string) => {
    const root = namespace === 'nav' ? enNav : namespace === 'dashboard.tutorial' ? enDashboard.tutorial : {}
    const t = (key: string, params?: Record<string, string | number>) => {
      let value: unknown = key.split('.').reduce<unknown>((acc, part) => (acc as Record<string, unknown>)?.[part], root)
      if (typeof value !== 'string') return key
      let text: string = value
      if (params) {
        for (const [name, replacement] of Object.entries(params)) {
          text = text.replace(`{${name}}`, String(replacement))
        }
      }
      return text
    }
    t.has = (key: string) => key.split('.').reduce<unknown>((acc, part) => (acc as Record<string, unknown>)?.[part], root) !== undefined
    return t
  },
}))

vi.mock('@/lib/hooks/use-scan-credits', () => ({
  useScanAllowance: () => ({ data: { weekly_total: 4, weekly_remaining: 4 } }),
  useWardrobeProgress: () => ({ data: { required: 12, valid_count: 0, unlocked: false, remaining: 12 } }),
  useReferralStats: () => ({ data: { monthly_limit: 7, successful_this_month: 0 } }),
}))

function ReopenButton() {
  const { open } = useTutorial()
  return <button type="button" onClick={open}>{enNav.howItWorks}</button>
}

function renderProvider(userId = 'user-1', autoOpen = true) {
  return render(
    <HowItWorksProvider userId={userId} autoOpen={autoOpen}>
      <ReopenButton />
    </HowItWorksProvider>
  )
}

beforeEach(() => {
  window.localStorage.clear()
})

describe('HowItWorksProvider', () => {
  it('opens automatically once after login and walks through all four steps', () => {
    renderProvider()
    expect(screen.getByText(enDashboard.tutorial.steps.wardrobe.title)).toBeTruthy()
    expect(screen.getByText('Step 1 of 4')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: enDashboard.tutorial.next }))
    expect(screen.getByText(enDashboard.tutorial.steps.scans.title)).toBeTruthy()
    expect(screen.getByText('Your free allowance is 4 scans every 7 days from signup; unused scans expire.')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: enDashboard.tutorial.next }))
    expect(screen.getByText(enDashboard.tutorial.steps.suggestions.title)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: enDashboard.tutorial.next }))
    expect(screen.getByText(enDashboard.tutorial.steps.referrals.title)).toBeTruthy()
    expect(screen.getByText('Earn up to 7 inviter rewards per calendar month.')).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: enDashboard.tutorial.finish }))
    expect(screen.queryByText(enDashboard.tutorial.steps.referrals.title)).toBeNull()
    expect(window.localStorage.getItem('wearmix:how-it-works-seen:user-1')).toBe('1')
  }, 15000)

  it('does not reopen automatically once dismissed, but can be reopened from the header', () => {
    window.localStorage.setItem('wearmix:how-it-works-seen:user-1', '1')
    renderProvider()
    expect(screen.queryByText(enDashboard.tutorial.steps.wardrobe.title)).toBeNull()

    fireEvent.click(screen.getByRole('button', { name: enNav.howItWorks }))
    expect(screen.getByText(enDashboard.tutorial.steps.wardrobe.title)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: enDashboard.tutorial.skip }))
    expect(screen.queryByText(enDashboard.tutorial.steps.wardrobe.title)).toBeNull()
  })

  it('does not auto-open when onboarding is still required', () => {
    renderProvider('user-2', false)
    expect(screen.queryByText(enDashboard.tutorial.steps.wardrobe.title)).toBeNull()
  })
})
