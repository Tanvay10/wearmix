import React from 'react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { beforeAll, describe, expect, it, vi } from 'vitest'
import { FirstItemStep } from '@/components/first-item-step'

vi.mock('@/lib/hooks/use-items', () => ({
  useCreateItem: () => ({ mutateAsync: vi.fn(async () => ({})), isPending: false }),
}))
vi.mock('@/lib/hooks/use-translated-constants', () => ({
  useClothingTypes: () => [{ value: 'shirt', label: 'Shirt' }],
  useSubtypeLabel: () => (value: string) => value,
  useTypeLabel: () => (value: string) => value,
}))

beforeAll(() => {
  URL.createObjectURL = vi.fn(() => 'blob:preview')
  URL.revokeObjectURL = vi.fn()
})

function renderStep() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <FirstItemStep onNext={() => {}} onSkip={() => {}} />
    </QueryClientProvider>,
  )
}

describe('onboarding first item photo choice', () => {
  it('offers both camera capture and gallery choices', () => {
    renderStep()
    const camera = document.getElementById('first-item-camera') as HTMLInputElement
    const gallery = document.getElementById('first-item-gallery') as HTMLInputElement
    expect(camera).not.toBeNull()
    expect(gallery).not.toBeNull()
    expect(camera.getAttribute('capture')).toBe('environment')
    // The gallery input must NOT force the camera.
    expect(gallery.hasAttribute('capture')).toBe(false)
    expect(screen.getByText('firstItem.takePhoto')).toBeInTheDocument()
    expect(screen.getByText('firstItem.chooseFromGallery')).toBeInTheDocument()
  })

  it('accepts a gallery photo and shows its preview', async () => {
    renderStep()
    const gallery = document.getElementById('first-item-gallery') as HTMLInputElement
    fireEvent.change(gallery, {
      target: { files: [new File(['x'], 'shirt.jpg', { type: 'image/jpeg' })] },
    })
    expect(await screen.findByAltText('firstItem.previewAlt')).toBeInTheDocument()
  })
})
