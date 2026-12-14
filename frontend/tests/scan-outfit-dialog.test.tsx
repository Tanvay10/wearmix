import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ScanOutfitDialog } from '@/components/scan-outfit-dialog'
import { ApiError } from '@/lib/api'

const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }))
vi.mock('sonner', () => ({ toast }))
vi.mock('next-intl', () => ({
  useLocale: () => 'en',
  useTranslations: () => {
    const t = (key: string) => key
    t.has = () => false
    return t
  },
}))

const createMutateAsync = vi.hoisted(() => vi.fn())
const deleteMutate = vi.hoisted(() => vi.fn())
vi.mock('@/lib/hooks/use-items', () => ({
  useCreateItem: () => ({ mutateAsync: createMutateAsync, isPending: false }),
  useDeleteItem: () => ({ mutate: deleteMutate }),
}))

// The split dialog is covered by its own tests; here it only needs to report how it was left.
vi.mock('@/components/split-photo-dialog', () => ({
  SplitPhotoDialog: ({
    itemId,
    imageUrl,
    onClose,
    onDone,
  }: {
    itemId: string
    imageUrl: string
    onClose: () => void
    onDone?: () => void
  }) => (
    <div data-testid="split" data-item={itemId} data-image={imageUrl}>
      <button
        onClick={() => {
          onDone?.()
          onClose()
        }}
      >
        finish
      </button>
      <button onClick={onClose}>back-out</button>
    </div>
  ),
}))

const photo = () => new File(['x'], 'outfit.jpg', { type: 'image/jpeg' })

function renderDialog() {
  const onOpenChange = vi.fn()
  render(<ScanOutfitDialog open onOpenChange={onOpenChange} />)
  return { onOpenChange }
}

const choose = (file: File) =>
  fireEvent.change(screen.getByTestId('scan-outfit-input'), { target: { files: [file] } })

beforeEach(() => {
  createMutateAsync.mockReset()
  deleteMutate.mockReset()
  toast.success.mockReset()
  toast.error.mockReset()
  URL.createObjectURL = vi.fn(() => 'blob:preview')
  URL.revokeObjectURL = vi.fn()
})

describe('ScanOutfitDialog', () => {
  it('keeps scanning disabled until a photo is chosen', () => {
    renderDialog()
    expect(screen.getByRole('button', { name: 'scan' })).toBeDisabled()
    choose(photo())
    expect(screen.getByRole('button', { name: 'scan' })).toBeEnabled()
  })

  it('rejects a file that is not an image', () => {
    renderDialog()
    choose(new File(['x'], 'notes.txt', { type: 'text/plain' }))
    expect(toast.error).toHaveBeenCalledWith('notAnImage')
    expect(screen.getByRole('button', { name: 'scan' })).toBeDisabled()
  })

  it('uploads without AI tagging, then opens the garment editor on the uploaded photo', async () => {
    createMutateAsync.mockResolvedValueOnce({ id: 'item-9', image_url: '/full.jpg', medium_url: '/medium.jpg' })
    renderDialog()
    choose(photo())
    fireEvent.click(screen.getByRole('button', { name: 'scan' }))

    const split = await screen.findByTestId('split')
    expect(split).toHaveAttribute('data-item', 'item-9')
    expect(split).toHaveAttribute('data-image', '/medium.jpg')

    const form = createMutateAsync.mock.calls[0][0] as FormData
    expect(form.get('skip_ai')).toBe('true')
    expect((form.get('image') as File).name).toBe('outfit.jpg')
  })

  it('keeps the uploaded photo when the split succeeds', async () => {
    createMutateAsync.mockResolvedValueOnce({ id: 'item-9', image_url: '/full.jpg' })
    const { onOpenChange } = renderDialog()
    choose(photo())
    fireEvent.click(screen.getByRole('button', { name: 'scan' }))

    fireEvent.click(await screen.findByRole('button', { name: 'finish' }))

    expect(deleteMutate).not.toHaveBeenCalled()
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })

  it('removes the temporary upload when the user backs out of the editor', async () => {
    createMutateAsync.mockResolvedValueOnce({ id: 'item-9', image_url: '/full.jpg' })
    const { onOpenChange } = renderDialog()
    choose(photo())
    fireEvent.click(screen.getByRole('button', { name: 'scan' }))

    fireEvent.click(await screen.findByRole('button', { name: 'back-out' }))

    expect(deleteMutate).toHaveBeenCalledWith('item-9')
    expect(onOpenChange).toHaveBeenCalledWith(false)
  })

  it('shows an inline retry message and opens no editor when the upload fails', async () => {
    createMutateAsync.mockRejectedValueOnce(
      new ApiError('Raw server text', 500, { detail: 'Raw server text' }),
    )
    renderDialog()
    choose(photo())
    fireEvent.click(screen.getByRole('button', { name: 'scan' }))

    expect(await screen.findByRole('alert')).toHaveTextContent('uploadFailed')
    expect(toast.error).not.toHaveBeenCalled()
    expect(screen.queryByTestId('split')).not.toBeInTheDocument()
    expect(deleteMutate).not.toHaveBeenCalled()
  })

  it('discards an upload that came back without a usable image address', async () => {
    createMutateAsync.mockResolvedValueOnce({ id: 'item-9' })
    renderDialog()
    choose(photo())
    fireEvent.click(screen.getByRole('button', { name: 'scan' }))

    await waitFor(() => expect(deleteMutate).toHaveBeenCalledWith('item-9'))
    expect(screen.getByRole('alert')).toHaveTextContent('uploadFailed')
    expect(screen.queryByTestId('split')).not.toBeInTheDocument()
  })
})
