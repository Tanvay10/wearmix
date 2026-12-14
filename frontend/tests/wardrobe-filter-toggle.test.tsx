import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import WardrobePage from '@/app/dashboard/wardrobe/page'
import { api } from '@/lib/api'

const nav = vi.hoisted(() => ({ params: new URLSearchParams() }))

vi.unmock('next-intl')
vi.mock('next/navigation', () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), prefetch: vi.fn(), back: vi.fn() }),
  usePathname: () => '/dashboard/wardrobe',
  useSearchParams: () => nav.params,
}))
vi.mock('@/lib/api', () => ({
  api: { get: vi.fn(), post: vi.fn() },
  setAccessToken: vi.fn(),
}))

function messages(namespace: string) {
  return JSON.parse(
    readFileSync(resolve(__dirname, '..', 'messages', 'en', `${namespace}.json`), 'utf8'),
  )
}

function wrapper({ children }: { children: ReactNode }) {
  const all = Object.fromEntries(
    ['wardrobe', 'constants', 'common'].map((ns) => [ns, messages(ns)]),
  )
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, staleTime: Infinity } },
  })
  client.setQueryData(['user-profile'], { timezone: 'UTC' })
  return (
    <QueryClientProvider client={client}>
      <NextIntlClientProvider locale="en" messages={all} onError={() => {}}>
        {children}
      </NextIntlClientProvider>
    </QueryClientProvider>
  )
}

function mockEmptyWardrobe() {
  vi.mocked(api.get).mockImplementation(async (path) =>
    path === '/items'
      ? { items: [], total: 0, page: 1, page_size: 20, has_more: false }
      : path === '/items/types'
        ? []
        : {}
  )
}

describe('wardrobe views and category filter', () => {
  it('shows All/Favorites views and no search bar', async () => {
    nav.params = new URLSearchParams()
    mockEmptyWardrobe()

    render(<WardrobePage />, { wrapper })

    expect(await screen.findByRole('button', { name: 'All' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Favorites' })).toBeInTheDocument()
    expect(screen.queryByPlaceholderText('Search items...')).not.toBeInTheDocument()
  })

  it('uses favorites view from URL and exposes category filter', async () => {
    nav.params = new URLSearchParams('favorite=true&type=shirt')
    mockEmptyWardrobe()

    render(<WardrobePage />, { wrapper })

    await screen.findByRole('button', { name: 'Favorites' })
    await waitFor(() => {
      const call = vi.mocked(api.get).mock.calls.find(([p]) => p === '/items')
      expect(call?.[1]).toMatchObject({ params: expect.objectContaining({ favorite: 'true', type: 'shirt' }) })
    })
    expect(screen.getByRole('combobox', { name: 'Category' })).toBeInTheDocument()
  })
})
