import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

import FeedbackDetailPage from '@/pages/FeedbackDetailPage'
import { feedbackService, tagService } from '@/services/feedbackService'
import { projectService } from '@/services/projectService'

import { makeAuth, testUser } from '../auth/testUtils'
import { makeFeedback, project, renderRoute, stubPointerApis, tag } from './pageUtils'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/services/projectService', () => ({
  projectService: { get: vi.fn(), list: vi.fn() },
}))
vi.mock('@/services/feedbackService', () => ({
  feedbackService: { get: vi.fn(), update: vi.fn(), remove: vi.fn() },
  tagService: { list: vi.fn(), create: vi.fn() },
}))

const mocks = {
  project: vi.mocked(projectService),
  feedback: vi.mocked(feedbackService),
  tags: vi.mocked(tagService),
}

const XSS = '<img src=x onerror=alert(1)>'

function renderDetail(id = '5') {
  return renderRoute(<FeedbackDetailPage />, { route: `/feedback/${id}`, path: '/feedback/:id' })
}

describe('FeedbackDetailPage', () => {
  beforeAll(() => {
    stubPointerApis()
  })

  beforeEach(() => {
    vi.clearAllMocks()
    mocks.project.get.mockResolvedValue(project)
    mocks.tags.list.mockResolvedValue([tag])
  })

  it('renders user-submitted HTML as inert text (no element is created)', async () => {
    mocks.feedback.get.mockResolvedValue(
      makeFeedback({
        title: `<script>alert('t')</script>`,
        message: XSS,
        submitter_name: '<b>bold</b>',
      }),
    )
    const { container } = renderDetail()

    expect(await screen.findByText(XSS)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: `<script>alert('t')</script>` })).toBeInTheDocument()
    expect(screen.getByText('<b>bold</b>')).toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('script')).toBeNull()
    expect(container.querySelector('b')).toBeNull()
  })

  it('shows metadata and a back link to the project inbox', async () => {
    mocks.feedback.get.mockResolvedValue(
      makeFeedback({ submitter_email: 'ann@example.com', source: 'manual', tags: [tag] }),
    )
    renderDetail()
    expect(await screen.findByRole('link', { name: /back to acme app/i })).toHaveAttribute(
      'href',
      '/projects/7/feedback',
    )
    expect(screen.getByRole('link', { name: 'ann@example.com' })).toHaveAttribute(
      'href',
      'mailto:ann@example.com',
    )
    expect(screen.getByText('Added manually')).toBeInTheDocument()
    expect(screen.getByText('Anonymous')).toBeInTheDocument()
  })

  it('changing the status calls update and toasts', async () => {
    const original = makeFeedback()
    mocks.feedback.get
      .mockResolvedValueOnce(original)
      .mockResolvedValue({ ...original, status: 'done' }) // refetch after invalidation
    mocks.feedback.update.mockResolvedValue({ ...original, status: 'done' })
    const user = userEvent.setup()
    renderDetail()

    await user.click(await screen.findByRole('combobox', { name: 'Status' }))
    await user.click(await screen.findByRole('option', { name: 'Done' }))

    await waitFor(() => expect(mocks.feedback.update).toHaveBeenCalledWith(5, { status: 'done' }))
    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('Status set to Done'))
    await waitFor(() =>
      expect(screen.getByRole('combobox', { name: 'Status' })).toHaveTextContent('Done'),
    )
  })

  it('changing the category calls update; failures roll back and toast the error', async () => {
    const original = makeFeedback({ category: 'bug' })
    mocks.feedback.get.mockResolvedValue(original)
    mocks.feedback.update.mockRejectedValue(new Error('Server says no'))
    const user = userEvent.setup()
    renderDetail()

    await user.click(await screen.findByRole('combobox', { name: 'Category' }))
    await user.click(await screen.findByRole('option', { name: 'Praise' }))

    await waitFor(() =>
      expect(mocks.feedback.update).toHaveBeenCalledWith(5, { category: 'praise' }),
    )
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('Server says no'))
    await waitFor(() =>
      expect(screen.getByRole('combobox', { name: 'Category' })).toHaveTextContent('Bug'),
    )
  })

  it('shows "feedback not found" for a failed load', async () => {
    mocks.feedback.get.mockRejectedValue(new Error('Feedback not found'))
    renderDetail()
    expect(await screen.findByRole('heading', { name: 'Feedback not found' })).toBeInTheDocument()
  })

  it('treats a non-numeric id as not found without calling the API', () => {
    renderDetail('abc')
    expect(screen.getByRole('heading', { name: 'Feedback not found' })).toBeInTheDocument()
    expect(mocks.feedback.get).not.toHaveBeenCalled()
  })

  it("is read-only for an admin viewing another user's feedback", async () => {
    mocks.project.get.mockResolvedValue({
      ...project,
      user_id: 2,
      owner_name: 'Grace Hopper',
      owner_email: 'grace@example.com',
    })
    mocks.feedback.get.mockResolvedValue(makeFeedback({ tags: [tag] }))
    renderRoute(<FeedbackDetailPage />, {
      route: '/feedback/5',
      path: '/feedback/:id',
      auth: makeAuth({ user: { ...testUser, is_admin: true } }),
    })

    expect(await screen.findByTestId('read-only-banner')).toHaveTextContent(
      'Read-only — this project belongs to Grace Hopper (grace@example.com). Admins can view but not change it.',
    )
    expect(screen.getByRole('combobox', { name: 'Status' })).toBeDisabled()
    expect(screen.getByRole('combobox', { name: 'Category' })).toBeDisabled()
    expect(screen.queryByRole('button', { name: /delete/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Edit tags' })).toBeDisabled()
    expect(mocks.feedback.update).not.toHaveBeenCalled()
  })

  it('stays editable for the owner (no banner, delete visible)', async () => {
    mocks.feedback.get.mockResolvedValue(makeFeedback())
    renderDetail()
    expect(await screen.findByRole('link', { name: /back to acme app/i })).toBeInTheDocument()
    expect(screen.queryByTestId('read-only-banner')).not.toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Status' })).toBeEnabled()
    expect(screen.getByRole('button', { name: /delete/i })).toBeInTheDocument()
  })
})
