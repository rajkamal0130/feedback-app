import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AdminRoute } from '@/components/auth/AdminRoute'
import { AuthContext } from '@/context/AuthContext'
import DashboardPage from '@/pages/DashboardPage'
import { analyticsService } from '@/services/analyticsService'
import { projectService } from '@/services/projectService'
import type { DashboardOverview } from '@/types'

import { makeAuth, testUser } from '../auth/testUtils'
import { LocationProbe } from './LocationProbe'
import { makeFeedback, project, renderRoute } from './pageUtils'

vi.mock('@/services/projectService', () => ({
  projectService: { list: vi.fn(), get: vi.fn() },
}))
vi.mock('@/services/analyticsService', () => ({
  analyticsService: { overview: vi.fn() },
}))

const mocks = { project: vi.mocked(projectService), analytics: vi.mocked(analyticsService) }

const emptyOverview: DashboardOverview = {
  total_projects: 0,
  total_feedback: 0,
  new_feedback: 0,
  avg_rating: null,
  recent_feedback: [],
}

describe('DashboardPage', () => {
  beforeEach(() => vi.clearAllMocks())

  it('shows the "create your first project" empty state for a new user', async () => {
    mocks.project.list.mockResolvedValue([])
    mocks.analytics.overview.mockResolvedValue(emptyOverview)
    renderRoute(<DashboardPage />, { route: '/dashboard', path: '/dashboard' })
    expect(
      await screen.findByRole('heading', { name: 'Create your first project' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create your first project/i })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Ada')
  })

  it('shows "no feedback yet" when projects exist but nothing was submitted', async () => {
    mocks.project.list.mockResolvedValue([project])
    mocks.analytics.overview.mockResolvedValue({ ...emptyOverview, total_projects: 1 })
    renderRoute(<DashboardPage />, { route: '/dashboard', path: '/dashboard' })
    expect(await screen.findByText('No feedback yet')).toBeInTheDocument()
  })

  it('lists recent feedback as plain text linked to its detail page', async () => {
    const xss = '<img src=x onerror=alert(1)>'
    mocks.project.list.mockResolvedValue([project])
    mocks.analytics.overview.mockResolvedValue({
      total_projects: 1,
      total_feedback: 12,
      new_feedback: 4,
      avg_rating: 4.25,
      recent_feedback: [makeFeedback({ id: 11, title: xss })],
    })
    const { container } = renderRoute(<DashboardPage />, {
      route: '/dashboard',
      path: '/dashboard',
    })
    expect(await screen.findByRole('link', { name: xss })).toHaveAttribute('href', '/feedback/11')
    expect(container.querySelector('img')).toBeNull()
    expect(screen.getAllByRole('link', { name: 'Acme App' }).length).toBeGreaterThan(0)
  })
})

describe('DashboardPage (admin scope)', () => {
  beforeEach(() => vi.clearAllMocks())

  const admin = makeAuth({ user: { ...testUser, is_admin: true } })
  const others = { ...project, id: 8, user_id: 2, name: 'Beta', owner_name: 'Grace Hopper', owner_email: 'grace@example.com' }

  it("requests the overview and projects with scope 'all' for admins by default", async () => {
    mocks.project.list.mockResolvedValue([project, others])
    mocks.analytics.overview.mockResolvedValue({ ...emptyOverview, total_projects: 2, total_feedback: 9 })
    renderRoute(<DashboardPage />, { route: '/dashboard', path: '/dashboard', auth: admin })
    expect(await screen.findByRole('heading', { name: 'All projects' })).toBeInTheDocument()
    expect(mocks.analytics.overview).toHaveBeenCalledWith('all')
    expect(mocks.project.list).toHaveBeenCalledWith('all')
    expect(await screen.findByText('9')).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'All projects' })).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Ada')
  })

  it("uses scope 'mine' when the admin picks My projects in the URL", async () => {
    mocks.project.list.mockResolvedValue([project])
    mocks.analytics.overview.mockResolvedValue({ ...emptyOverview, total_projects: 1 })
    renderRoute(<DashboardPage />, { route: '/dashboard?scope=mine', path: '/dashboard', auth: admin })
    expect(await screen.findByRole('heading', { name: 'Your projects' })).toBeInTheDocument()
    expect(mocks.analytics.overview).toHaveBeenCalledWith('mine')
    expect(mocks.analytics.overview).not.toHaveBeenCalledWith('all')
  })

  it('shows a platform empty state (not onboarding) when there are no projects at all', async () => {
    mocks.project.list.mockResolvedValue([])
    mocks.analytics.overview.mockResolvedValue(emptyOverview)
    renderRoute(<DashboardPage />, { route: '/dashboard', path: '/dashboard', auth: admin })
    expect(await screen.findByText('No projects on the platform yet')).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Create your first project' })).not.toBeInTheDocument()
  })

  it("non-admins always request 'mine' and see no toggle", async () => {
    mocks.project.list.mockResolvedValue([project])
    mocks.analytics.overview.mockResolvedValue({ ...emptyOverview, total_projects: 1 })
    renderRoute(<DashboardPage />, { route: '/dashboard?scope=all', path: '/dashboard' })
    expect(await screen.findByText('No feedback yet')).toBeInTheDocument()
    expect(mocks.analytics.overview).toHaveBeenCalledWith('mine')
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
  })
})

describe('AdminRoute', () => {
  function renderAdmin(auth: ReturnType<typeof makeAuth>) {
    return render(
      <AuthContext.Provider value={auth}>
        <MemoryRouter initialEntries={['/admin']}>
          <Routes>
            <Route element={<AdminRoute />}>
              <Route path="/admin" element={<p>admin area</p>} />
            </Route>
            <Route path="*" element={null} />
          </Routes>
          <LocationProbe />
        </MemoryRouter>
      </AuthContext.Provider>,
    )
  }

  it('renders nothing protected while auth is loading', () => {
    renderAdmin(makeAuth({ isLoading: true }))
    expect(screen.queryByText('admin area')).not.toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent('/admin')
  })

  it('redirects anonymous users to /login', () => {
    renderAdmin(makeAuth({ user: null }))
    expect(screen.getByTestId('location')).toHaveTextContent('/login')
    expect(screen.queryByText('admin area')).not.toBeInTheDocument()
  })

  it('redirects non-admins to /dashboard', () => {
    renderAdmin(makeAuth({ user: { ...testUser, is_admin: false } }))
    expect(screen.getByTestId('location')).toHaveTextContent('/dashboard')
  })

  it('renders the admin outlet for admins', () => {
    renderAdmin(makeAuth({ user: { ...testUser, is_admin: true } }))
    expect(screen.getByText('admin area')).toBeInTheDocument()
  })
})
