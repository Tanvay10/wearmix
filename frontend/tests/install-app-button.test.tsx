import React from 'react'
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { InstallAppButton } from '@/components/install-app-button'

describe('InstallAppButton', () => {
  it('shows manual instructions when no install prompt is available (e.g. iOS)', async () => {
    render(<InstallAppButton />)
    fireEvent.click(await screen.findByRole('button', { name: /installApp/ }))
    expect(await screen.findByText('installHelpDescription')).toBeInTheDocument()
    expect(screen.getByText('installHelpStep2')).toBeInTheDocument()
  })

  it('prompts through the captured beforeinstallprompt event', async () => {
    const prompt = vi.fn(async () => {})
    const event = new Event('beforeinstallprompt') as Event & {
      prompt: () => Promise<void>
      userChoice: Promise<{ outcome: string }>
    }
    event.prompt = prompt
    event.userChoice = Promise.resolve({ outcome: 'accepted' })

    render(<InstallAppButton />)
    const button = await screen.findByRole('button', { name: /installApp/ })
    act(() => {
      window.dispatchEvent(event)
    })

    fireEvent.click(button)
    await waitFor(() => expect(prompt).toHaveBeenCalled())
  })
})
