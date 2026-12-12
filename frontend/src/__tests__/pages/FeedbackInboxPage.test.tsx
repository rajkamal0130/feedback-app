import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { format } from 'date-fns'
import { toast } from 'sonner'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import FeedbackInboxPage from '@/pages/FeedbackInboxPage'
import { analyticsService } from '@/services/analyticsService'
import { feedbackService, tagService } from '@/services/feedbackService'
import { projectService } from '@/services/projectService'
import type { Feedback, Page } from '@/types'

import { makeAuth, testUser } from '../auth/testUtils'
import { makeFeedback, project, renderRoute, tag } from './pageUtils'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/services/projectService', () => ({
  projectService: { get: vi.fn(), list: vi.fn() },
}))
vi.mock('@/services/feedbackService', () => ({
  feedbackService: { list: vi.fn(), create: vi.fn() },
  tagService: { list: vi.fn(), create: vi.fn() },
}))
vi.mock('@/services/analyticsService', () => ({
  analyticsService: { exportCsv: vi.fn() },
}))

const mocks = {
  project: vi.mocked(projectService),
  feedback: vi.mocked(feedbackService),
  tags: vi.mocked(tagService),
  analytics: vi.mocked(analyticsService),
}

function page(items: Feedback[], total = items.length, pageNo = 1): Page<Feedback> {
  return { items, total, page: pageNo, page_size: 20 }
}

function renderInbox(search = '') {
  return renderRoute(<FeedbackInboxPage />, {
    route: `/projects/7/feedback${search}`,
    path: '/projects/:id/feedback',
  })
}

const location = () => screen.getByTestId('location').textContent

describe('FeedbackInboxPage', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mocks.project.get.mockResolvedValue(project)
    mocks.tags.list.mockResolvedValue([tag])
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('parses filters from the URL and passes them to the API', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()], 41, 2))
    renderInbox('?status=new&category=bug&rating=2&tag_id=3&from=2026-03-01&to=2026-03-31&q=login&page=2')

    expect(await screen.findByRole('link', { name: 'Login button broken' })).toBeInTheDocument()
    expect(mocks.feedback.list).toHaveBeenCalledWith(7, {
      status: 'new',
      category: 'bug',
      rating: 2,
      tag_id: 3,
      from: '2026-03-01',
      to: '2026-03-31',
      q: 'login',
      page: 2,
      page_size: 20,
    })
    expect(screen.getByRole('searchbox', { name: 'Search feedback' })).toHaveValue('login')
    expect(screen.getByText(/41 feedback items matching filters/)).toBeInTheDocument()
  })

  it('ignores invalid URL params instead of sending them', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()]))
    renderInbox('?status=bogus&rating=10&page=-1&from=yesterday')
    await screen.findByRole('link', { name: 'Login button broken' })
    expect(mocks.feedback.list).toHaveBeenCalledWith(7, expect.objectContaining({ page: 1 }))
    const filters = mocks.feedback.list.mock.calls[0][1] ?? {}
    expect(filters.status).toBeUndefined()
    expect(filters.rating).toBeUndefined()
    expect(filters.from).toBeUndefined()
  })

  it('writes filter changes back to the URL and resets the page', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()], 30, 2))
    const user = userEvent.setup()
    renderInbox('?status=new&page=2')
    await screen.findByRole('link', { name: 'Login button broken' })

    await user.type(screen.getByRole('searchbox', { name: 'Search feedback' }), 'crash')
    await waitFor(() => expect(location()).toBe('/projects/7/feedback?status=new&q=crash'))
    await waitFor(() =>
      expect(mocks.feedback.list).toHaveBeenLastCalledWith(
        7,
        expect.objectContaining({ status: 'new', q: 'crash', page: 1 }),
      ),
    )

    await user.type(screen.getByLabelText('From'), '2026-02-01')
    await waitFor(() =>
      expect(location()).toBe('/projects/7/feedback?status=new&from=2026-02-01&q=crash'),
    )
  })

  it('paginates via the URL', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()], 45, 1))
    const user = userEvent.setup()
    renderInbox()
    await screen.findByRole('link', { name: 'Login button broken' })
    await user.click(screen.getByRole('button', { name: /next/i }))
    await waitFor(() => expect(location()).toBe('/projects/7/feedback?page=2'))
  })

  it('shows the "no feedback yet" empty state with the public link and disables export', async () => {
    mocks.feedback.list.mockResolvedValue(page([], 0))
    renderInbox()
    expect(await screen.findByText('No feedback yet')).toBeInTheDocument()
    expect(screen.getByText(`${window.location.origin}/f/acme-app`)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /export csv/i })).toBeDisabled()
    expect(screen.queryByRole('searchbox')).not.toBeInTheDocument()
  })

  it('shows "no matching feedback" when filters exclude everything and can clear them', async () => {
    mocks.feedback.list.mockResolvedValue(page([], 0))
    const user = userEvent.setup()
    renderInbox('?category=praise&q=zzz')
    expect(await screen.findByText('No matching feedback')).toBeInTheDocument()
    expect(screen.queryByText('No feedback yet')).not.toBeInTheDocument()

    const clearButtons = screen.getAllByRole('button', { name: /clear filters/i })
    await user.click(clearButtons[clearButtons.length - 1])
    await waitFor(() => expect(location()).toBe('/projects/7/feedback'))
  })

  it('offers to go back to page 1 when the page is past the end', async () => {
    mocks.feedback.list.mockResolvedValue(page([], 3, 5))
    const user = userEvent.setup()
    renderInbox('?page=5')
    await user.click(await screen.findByRole('button', { name: 'Go to first page' }))
    await waitFor(() => expect(location()).toBe('/projects/7/feedback'))
  })

  it('exports the filtered feedback as a CSV download', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()]))
    const blob = new Blob(['id,title\n1,x\n'], { type: 'text/csv' })
    mocks.analytics.exportCsv.mockResolvedValue(blob)
    const createObjectURL = vi.fn(() => 'blob:csv')
    const revokeObjectURL = vi.fn()
    Object.assign(URL, { createObjectURL, revokeObjectURL })
    const clicked: HTMLAnchorElement[] = []
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicked.push(this)
    })
    const user = userEvent.setup()
    renderInbox('?status=done&q=crash&page=3')
    await screen.findByRole('link', { name: 'Login button broken' })

    await user.click(screen.getByRole('button', { name: /export csv/i }))

    await waitFor(() => expect(toast.success).toHaveBeenCalledWith('CSV export downloaded'))
    // Pagination is stripped: the export contains every matching row.
    expect(mocks.analytics.exportCsv).toHaveBeenCalledWith(7, {
      status: 'done',
      category: undefined,
      rating: undefined,
      tag_id: undefined,
      from: undefined,
      to: undefined,
      q: 'crash',
    })
    expect(createObjectURL).toHaveBeenCalledWith(blob)
    expect(clicked).toHaveLength(1)
    expect(clicked[0].download).toBe(`acme-app-feedback-${format(new Date(), 'yyyy-MM-dd')}.csv`)
    expect(clicked[0].href).toBe('blob:csv')
    expect(document.body.contains(clicked[0])).toBe(false)
  })

  it('reports export failures', async () => {
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()]))
    mocks.analytics.exportCsv.mockRejectedValue(new Error('boom'))
    const user = userEvent.setup()
    renderInbox()
    await screen.findByRole('link', { name: 'Login button broken' })
    await user.click(screen.getByRole('button', { name: /export csv/i }))
    await waitFor(() => expect(toast.error).toHaveBeenCalledWith('boom'))
  })

  it('renders submitted HTML in titles as plain text', async () => {
    const xss = '<img src=x onerror=alert(1)>'
    mocks.feedback.list.mockResolvedValue(page([makeFeedback({ title: xss })]))
    const { container } = renderInbox()
    expect(await screen.findByRole('link', { name: xss })).toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
  })

  it('shows "project not found" when the project request fails', async () => {
    mocks.project.get.mockRejectedValue(new Error('Project not found'))
    mocks.feedback.list.mockResolvedValue(page([]))
    renderInbox()
    expect(await screen.findByRole('heading', { name: 'Project not found' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to projects' })).toHaveAttribute(
      'href',
      '/projects',
    )
  })

  it("hides Add feedback but keeps Export / Analytics / Public form for an admin viewing another user's project", async () => {
    mocks.project.get.mockResolvedValue({
      ...project,
      user_id: 2,
      owner_name: 'Grace Hopper',
      owner_email: 'grace@example.com',
    })
    mocks.feedback.list.mockResolvedValue(page([makeFeedback()]))
    renderRoute(<FeedbackInboxPage />, {
      route: '/projects/7/feedback',
      path: '/projects/:id/feedback',
      auth: makeAuth({ user: { ...testUser, is_admin: true } }),
    })

    expect(await screen.findByTestId('read-only-banner')).toHaveTextContent('Grace Hopper (grace@example.com)')
    expect(screen.queryByRole('button', { name: /add feedback/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /export csv/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /analytics/i })).toHaveAttribute('href', '/projects/7/analytics')
    expect(screen.getByRole('link', { name: /public form/i })).toHaveAttribute('href', '/f/acme-app')
  })
})
