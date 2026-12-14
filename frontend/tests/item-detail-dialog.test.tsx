import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { NextIntlClientProvider } from 'next-intl'
import type { ReactNode } from 'react'
import { toast } from 'sonner'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import { ItemDetailDialog } from '@/components/item-detail-dialog'
import { emptyApiGet } from './api-mocks'
import { ApiError, api } from '@/lib/api'
import { createQueryClient } from '@/lib/query-client'
import type { Item } from '@/lib/types'

vi.unmock('next-intl')
vi.mock('@/lib/api', async () => ({
  ...(await vi.importActual('@/lib/api')),
  api: { get: vi.fn(), post: vi.fn(), patch: vi.fn(), delete: vi.fn() },
  setAccessToken: vi.fn(),
}))
vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn(), info: vi.fn() } }))

function catalog(namespace: string) {
  return JSON.parse(readFileSync(resolve(__dirname, '..', 'messages', 'en', `${namespace}.json`), 'utf8'))
}
const wardrobe = catalog('wardrobe')
const labels = wardrobe.itemDetail
const errorLabels = catalog('errors')

function Wrapper({ children }: { children: ReactNode }) {
  // The app's client, so the global error toast is live and a second toast would show.
  const client = createQueryClient(() => 'error')
  const all = Object.fromEntries(['wardrobe', 'constants', 'common', 'errors'].map((ns) => [ns, catalog(ns)]))
  return (
    <QueryClientProvider client={client}>
      <NextIntlClientProvider locale="en" messages={all} onError={() => {}}>
        {children}
      </NextIntlClientProvider>
    </QueryClientProvider>
  )
}

beforeAll(() => {
  // Radix Select calls these on open; jsdom does not implement them.
  Element.prototype.scrollIntoView = vi.fn()
  Element.prototype.hasPointerCapture = vi.fn(() => false)
  Element.prototype.releasePointerCapture = vi.fn()
})

const item = {
  id: 'i1',
  type: 'shirt',
  subtype: 'oxford',
  name: 'Oxford',
  status: 'ready',
  favorite: false,
  primary_color: 'navy',
  colors: ['navy'],
  tags: {
    colors: ['navy'],
    primary_color: 'navy',
    pattern: 'striped',
    style: ['preppy'],
    season: ['spring'],
    size: 'M',
    logprobs_confidence: 0.66,
  },
  images: [],
  image_url: 'https://example.test/i1.jpg?x=1',
  thumbnail_url: 'https://example.test/i1-thumb.jpg',
  wear_count: 0,
  wears_since_wash: 0,
  effective_wash_interval: 3,
} as unknown as Item

function renderDialog(overrides: Partial<Item> = {}) {
  render(<ItemDetailDialog item={{ ...item, ...overrides } as Item} open onOpenChange={() => {}} />, {
    wrapper: Wrapper,
  })
}

describe('item favourite toggle', () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset()
    vi.mocked(api.get).mockImplementation(emptyApiGet)
  })

  it('shows one translated toast when the favourite toggle fails', async () => {
    vi.mocked(api.patch).mockRejectedValue(new ApiError('raw server text', 500, {}))
    renderDialog()

    fireEvent.click(screen.getByTitle(labels.titles.toggleFavorite))

    await waitFor(() => expect(toast.error).toHaveBeenCalled())
    expect(toast.error).toHaveBeenCalledTimes(1)
    expect(toast.error).toHaveBeenCalledWith(labels.actions.saveError)
  })
})

describe('item detail icon-only buttons', () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset()
    vi.mocked(api.get).mockImplementation(emptyApiGet)
  })

  it('names the toolbar buttons with aria-label, not only a tooltip', async () => {
    renderDialog()
    await screen.findByTitle(labels.titles.findMatchingOutfits)
    for (const name of [
      labels.titles.toggleFavorite,
      labels.titles.findMatchingOutfits,
      labels.titles.suggestOutfit,
      labels.titles.rotateLeft,
      labels.titles.rotateRight,
      labels.titles.replaceImage,
      labels.titles.splitPhoto,
    ]) {
      expect(screen.getByTitle(name)).toHaveAttribute('aria-label', name)
    }
  })
})

describe('item detail main photo', () => {
  beforeEach(() => {
    vi.mocked(api.get).mockReset()
    vi.mocked(api.get).mockResolvedValue([])
  })

  it('shows the whole photo instead of cropping a tall garment', () => {
    renderDialog()
    const photo = screen.getByAltText('Oxford')
    expect(photo).toHaveClass('object-contain')
    expect(photo).not.toHaveClass('object-cover')
  })
})
