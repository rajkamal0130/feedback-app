import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AuthContext } from '@/context/AuthContext'
import ProjectAnalyticsPage from '@/pages/ProjectAnalyticsPage'
import { analyticsService } from '@/services/analyticsService'
import { projectService } from '@/services/projectService'
import type { AnalyticsSummary, ChartPoint, Project, TrendPoint } from '@/types'

import { makeAuth, testUser } from '../auth/testUtils'

vi.mock('@/services/analyticsService', () => ({
  analyticsService: {
    summary: vi.fn(),
    trend: vi.fn(),
    breakdown: vi.fn(),
    topTags: vi.fn(),
    exportCsv: vi.fn(),
    overview: vi.fn(),
  },
}))

vi.mock('@/services/projectService', () => ({
  projectService: { get: vi.fn(), list: vi.fn() },
}))

const project: Project = {
  id: 7,
  user_id: 1,
  owner_name: 'Ada Lovelace',
  owner_email: 'ada@example.com',
  name: 'Acme App',
  slug: 'acme-app',
  feedback_count: 0,
  description: null,
  is_active: true,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

const summary: AnalyticsSummary = {
  total: 240,
  new_in_period: 42,
  avg_rating: 4.2,
  resolved_pct: 37.5,
  new_in_period_change: 12.5,
  avg_rating_change: -3.2,
  resolved_pct_change: null,
}

const trend: TrendPoint[] = [
  { date: '2026-03-01', count: 3 },
  { date: '2026-03-02', count: 5 },
]

const zeros: ChartPoint[] = [
  { label: 'bug', value: 0 },
  { label: 'praise', value: 0 },
]

function renderPage(path = '/projects/7/analytics?from=2026-03-01&to=2026-03-30', auth = makeAuth({ user: testUser })) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <AuthContext.Provider value={auth}>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/projects/:id/analytics" element={<ProjectAnalyticsPage />} />
          </Routes>
        </MemoryRouter>
      </AuthContext.Provider>
    </QueryClientProvider>,
  )
}

describe('ProjectAnalyticsPage', () => {
  beforeEach(() => {
    vi.mocked(projectService.get).mockResolvedValue(project)
    vi.mocked(analyticsService.summary).mockResolvedValue(summary)
    vi.mocked(analyticsService.trend).mockResolvedValue(trend)
    vi.mocked(analyticsService.breakdown).mockImplementation(async (_id, by) =>
      by === 'category' ? [{ label: 'bug', value: 4 }, { label: 'praise', value: 2 }] : zeros,
    )
    vi.mocked(analyticsService.topTags).mockResolvedValue([])
  })

  it('renders stat tiles with deltas from the summary', async () => {
    renderPage()

    expect(await screen.findByRole('heading', { name: 'Acme App analytics' })).toBeInTheDocument()
    expect(await screen.findByText('42')).toBeInTheDocument()

    expect(screen.getByText('+12.5%')).toBeInTheDocument() // new_in_period_change
    expect(screen.getByText('-3.2%')).toBeInTheDocument() // avg_rating_change
    expect(screen.getByText('4.2')).toBeInTheDocument()
    expect(screen.getByText('38%')).toBeInTheDocument()
    // resolved_pct_change is null → no delta badge, so only two "vs previous" labels
    expect(screen.getAllByText('vs previous 30 days')).toHaveLength(2)

    expect(analyticsService.summary).toHaveBeenCalledWith(7, { from: '2026-03-01', to: '2026-03-30' })
    expect(analyticsService.trend).toHaveBeenCalledWith(7, 'day', { from: '2026-03-01', to: '2026-03-30' })
  })

  it('renders chart titles, accessible summaries and empty states', async () => {
    renderPage()

    const volume = await screen.findByRole('region', { name: 'Feedback volume' })
    expect(await within(volume).findByRole('img', { name: /Feedback volume: 8 feedback per day/ })).toBeInTheDocument()

    const category = screen.getByRole('region', { name: 'By category' })
    expect(await within(category).findByRole('img', { name: /Bug 4/ })).toBeInTheDocument()

    // all-zero breakdowns show empty states
    const status = screen.getByRole('region', { name: 'By status' })
    expect(await within(status).findByText(/No feedback in this period yet/)).toBeInTheDocument()
    const tags = screen.getByRole('region', { name: 'Top tags' })
    expect(await within(tags).findByText(/No tagged feedback/)).toBeInTheDocument()

    expect(screen.getByRole('link', { name: /Open inbox/ })).toHaveAttribute('href', '/projects/7/feedback')
    expect(screen.getByRole('button', { name: /Export CSV/ })).toBeInTheDocument()
  })

  it('auto-picks the week interval for a 90-day range', async () => {
    renderPage('/projects/7/analytics?from=2026-01-01&to=2026-03-31')
    await screen.findByRole('heading', { name: 'Acme App analytics' })
    expect(analyticsService.trend).toHaveBeenCalledWith(7, 'week', { from: '2026-01-01', to: '2026-03-31' })
  })

  it('shows an inline error with Retry when a chart query fails, and retries', async () => {
    vi.mocked(analyticsService.trend)
      .mockRejectedValueOnce(new Error('Trend service unavailable'))
      .mockResolvedValue(trend)
    const user = userEvent.setup()
    renderPage()

    const volume = await screen.findByRole('region', { name: 'Feedback volume' })
    const alert = await within(volume).findByRole('alert')
    expect(alert).toHaveTextContent('Trend service unavailable')
    // Error replaces the misleading "no feedback" empty state.
    expect(within(volume).queryByText(/No feedback in this period yet/)).not.toBeInTheDocument()

    await user.click(within(volume).getByRole('button', { name: 'Retry' }))
    expect(await within(volume).findByRole('img', { name: /Feedback volume: 8 feedback per day/ })).toBeInTheDocument()
    expect(analyticsService.trend).toHaveBeenCalledTimes(2)
  })

  it('shows the read-only banner (and keeps export) for an admin viewing another user\'s project', async () => {
    vi.mocked(projectService.get).mockResolvedValue({
      ...project,
      user_id: 2,
      owner_name: 'Grace Hopper',
      owner_email: 'grace@example.com',
    })
    renderPage(undefined, makeAuth({ user: { ...testUser, is_admin: true } }))
    expect(await screen.findByTestId('read-only-banner')).toHaveTextContent(
      'this project belongs to Grace Hopper (grace@example.com)',
    )
    expect(screen.getByRole('button', { name: /Export CSV/ })).toBeInTheDocument()
  })

  it('shows no banner to the owner', async () => {
    renderPage()
    await screen.findByRole('heading', { name: 'Acme App analytics' })
    expect(screen.queryByTestId('read-only-banner')).not.toBeInTheDocument()
  })
})
