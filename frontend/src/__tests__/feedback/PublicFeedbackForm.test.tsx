import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import PublicFeedbackPage from '@/pages/PublicFeedbackPage'
import { feedbackService } from '@/services/feedbackService'
import { projectService } from '@/services/projectService'
import type { MessageResponse } from '@/types'

import { renderWithProviders } from './testUtils'

vi.mock('@/services/projectService', () => ({
  projectService: { getPublic: vi.fn() },
}))
vi.mock('@/services/feedbackService', () => ({
  feedbackService: { submitPublic: vi.fn() },
}))

const getPublic = vi.mocked(projectService.getPublic)
const submitPublic = vi.mocked(feedbackService.submitPublic)

function axiosError(status: number): AxiosError {
  const headers = new AxiosHeaders()
  const response: AxiosResponse = { data: {}, status, statusText: '', headers, config: { headers } }
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', { headers }, null, response)
}

const submitResponse: MessageResponse = { message: 'Thanks for your feedback!' }

function renderPage() {
  return renderWithProviders(<PublicFeedbackPage />, { route: '/f/acme', path: '/f/:slug' })
}

describe('PublicFeedbackPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    getPublic.mockResolvedValue({ name: 'Acme App', slug: 'acme', description: 'Tell us anything' })
  })

  it('shows a friendly message when the project does not exist', async () => {
    getPublic.mockRejectedValue(axiosError(404))
    renderPage()
    expect(await screen.findByText("This feedback page doesn't exist or is closed")).toBeInTheDocument()
    expect(screen.getByText('FeedbackHub')).toBeInTheDocument()
  })

  it('validates required fields and email format', async () => {
    const user = userEvent.setup()
    renderPage()
    expect(await screen.findByRole('heading', { name: 'Acme App' })).toBeInTheDocument()

    await user.type(screen.getByLabelText(/email/i), 'not-an-email')
    await user.click(screen.getByRole('button', { name: /send feedback/i }))

    expect(await screen.findByText('Please add a short title')).toBeInTheDocument()
    expect(screen.getByText('Please describe your feedback')).toBeInTheDocument()
    expect(screen.getByText('Please enter a valid email address')).toBeInTheDocument()
    expect(submitPublic).not.toHaveBeenCalled()
  })

  it('updates the message character counter', async () => {
    const user = userEvent.setup()
    renderPage()
    await user.type(await screen.findByLabelText('Message'), 'Hello')
    expect(screen.getByText('5/5000')).toBeInTheDocument()
  })

  it('submits and shows the thank-you state, then allows sending another', async () => {
    submitPublic.mockResolvedValue(submitResponse)
    const user = userEvent.setup()
    renderPage()

    await user.type(await screen.findByLabelText('Title'), 'Love it')
    await user.type(screen.getByLabelText('Message'), 'Great product')
    await user.click(screen.getByRole('radio', { name: '4 stars' }))
    await user.click(screen.getByRole('button', { name: /send feedback/i }))

    expect(await screen.findByRole('heading', { name: 'Thank you!' })).toBeInTheDocument()
    expect(submitPublic).toHaveBeenCalledWith('acme', {
      title: 'Love it',
      message: 'Great product',
      category: 'other',
      rating: 4,
      submitter_name: null,
      submitter_email: null,
    })
    const body = submitPublic.mock.calls[0][1]
    expect(body).not.toHaveProperty('website')

    await user.click(screen.getByRole('button', { name: 'Send another' }))
    expect(await screen.findByLabelText('Title')).toHaveValue('')
  })

  it('shows a rate-limit message on 429', async () => {
    const err = axiosError(429)
    if (err.response) err.response.data = { detail: 'Rate limit exceeded: 5 per 1 minute' }
    submitPublic.mockRejectedValue(err)
    const user = userEvent.setup()
    renderPage()

    await user.type(await screen.findByLabelText('Title'), 'Spam?')
    await user.type(screen.getByLabelText('Message'), 'Not really')
    await user.click(screen.getByRole('button', { name: /send feedback/i }))

    await waitFor(() =>
      expect(
        screen.getByText("You're sending feedback too quickly, please try again in a minute"),
      ).toBeInTheDocument(),
    )
  })
})
