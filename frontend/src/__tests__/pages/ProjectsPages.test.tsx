import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { toast } from 'sonner'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import NewProjectPage from '@/pages/NewProjectPage'
import ProjectsPage from '@/pages/ProjectsPage'
import { projectService } from '@/services/projectService'

import { makeAuth, testUser } from '../auth/testUtils'
import { project, renderRoute } from './pageUtils'

vi.mock('sonner', () => ({ toast: { success: vi.fn(), error: vi.fn() } }))
vi.mock('@/services/projectService', () => ({
  projectService: { list: vi.fn(), get: vi.fn(), create: vi.fn() },
}))

const mocked = vi.mocked(projectService)
const location = () => screen.getByTestId('location').textContent

function apiError(status: number, detail: string): AxiosError {
  const response = {
    status,
    statusText: '',
    data: { detail },
    headers: {},
    config: { headers: new AxiosHeaders() },
  } as AxiosResponse
  return new AxiosError(detail, String(status), undefined, undefined, response)
}

describe('ProjectsPage', () => {
  beforeEach(() => vi.clearAllMocks())

  it('shows an empty state that links to project creation', async () => {
    mocked.list.mockResolvedValue([])
    const user = userEvent.setup()
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects' })
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /create your first project/i }))
    expect(location()).toBe('/projects/new')
  })

  it('lists projects with links to inbox and analytics', async () => {
    mocked.list.mockResolvedValue([project, { ...project, id: 8, name: 'Beta', slug: 'beta' }])
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects' })
    expect(await screen.findByText('Acme App')).toBeInTheDocument()
    expect(screen.getByText('Beta')).toBeInTheDocument()
    const hrefs = screen.getAllByRole('link').map((a) => a.getAttribute('href'))
    expect(hrefs).toEqual(expect.arrayContaining(['/projects/7/feedback', '/projects/8/analytics']))
    expect(screen.getByRole('button', { name: /new project/i })).toBeInTheDocument()
  })

  it('shows an error state with retry', async () => {
    mocked.list.mockRejectedValueOnce(apiError(500, 'Database exploded')).mockResolvedValue([])
    const user = userEvent.setup()
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects' })
    expect(await screen.findByText('Could not load projects')).toBeInTheDocument()
    expect(screen.getByText('Database exploded')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByText('No projects yet')).toBeInTheDocument()
  })
})

describe('ProjectsPage (admin scope)', () => {
  beforeEach(() => vi.clearAllMocks())

  const admin = makeAuth({ user: { ...testUser, is_admin: true } })
  const others = { ...project, id: 8, user_id: 2, name: 'Beta', slug: 'beta', owner_name: 'Grace Hopper', owner_email: 'grace@example.com' }

  it("defaults admins to 'all': shows owners, a read-only badge and hides Settings for others' projects", async () => {
    mocked.list.mockResolvedValue([project, others])
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects', auth: admin })
    expect(await screen.findByText('Beta')).toBeInTheDocument()
    expect(mocked.list).toHaveBeenCalledWith('all')
    expect(screen.getByText('Owner: Ada Lovelace')).toBeInTheDocument()
    expect(screen.getByText('Owner: Grace Hopper')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Settings for Acme App' })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Settings for Beta' })).not.toBeInTheDocument()
    expect(screen.getAllByText('Read-only')).toHaveLength(1)
    const hrefs = screen.getAllByRole('link').map((a) => a.getAttribute('href'))
    expect(hrefs).toEqual(expect.arrayContaining(['/projects/8/feedback', '/projects/8/analytics']))
  })

  it("switches to 'mine' and hides owners", async () => {
    mocked.list.mockImplementation(async (scope) => (scope === 'all' ? [project, others] : [project]))
    const user = userEvent.setup()
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects', auth: admin })
    await screen.findByText('Beta')
    await user.click(screen.getByRole('tab', { name: 'My projects' }))
    await waitFor(() => expect(screen.queryByText('Beta')).not.toBeInTheDocument())
    expect(mocked.list).toHaveBeenLastCalledWith('mine')
    expect(screen.queryByText(/^Owner:/)).not.toBeInTheDocument()
  })

  it('adapts the empty state for the all scope', async () => {
    mocked.list.mockResolvedValue([])
    renderRoute(<ProjectsPage />, { route: '/projects', path: '/projects', auth: admin })
    expect(await screen.findByText('No projects on the platform yet')).toBeInTheDocument()
  })

  it("non-admins request 'mine' and see no toggle", async () => {
    mocked.list.mockResolvedValue([project])
    renderRoute(<ProjectsPage />, { route: '/projects?scope=all', path: '/projects' })
    expect(await screen.findByText('Acme App')).toBeInTheDocument()
    expect(mocked.list).toHaveBeenCalledWith('mine')
    expect(screen.queryByRole('tablist')).not.toBeInTheDocument()
    expect(screen.queryByText(/^Owner:/)).not.toBeInTheDocument()
  })
})

describe('NewProjectPage', () => {
  beforeEach(() => vi.clearAllMocks())

  function renderNew() {
    return renderRoute(<NewProjectPage />, { route: '/projects/new', path: '/projects/new' })
  }

  it('creates a project and navigates to its inbox', async () => {
    mocked.create.mockResolvedValue({ ...project, id: 9, name: 'Shiny', slug: 'shiny' })
    const user = userEvent.setup()
    renderNew()

    await user.type(screen.getByLabelText('Name'), '  Shiny  ')
    expect(screen.getByTestId('public-url-preview')).toHaveTextContent('/f/shiny')
    await user.click(screen.getByRole('button', { name: 'Create project' }))

    await waitFor(() => expect(location()).toBe('/projects/9/feedback'))
    expect(mocked.create.mock.calls[0][0]).toEqual({ name: 'Shiny', description: null })
    expect(toast.success).toHaveBeenCalledWith('Project "Shiny" created')
  })

  it('sends a custom slug and description', async () => {
    mocked.create.mockResolvedValue({ ...project, id: 10 })
    const user = userEvent.setup()
    renderNew()
    await user.type(screen.getByLabelText('Name'), 'Thing')
    await user.type(screen.getByLabelText('Description'), 'About it')
    await user.type(screen.getByLabelText('Public URL slug'), 'my-thing')
    await user.click(screen.getByRole('button', { name: 'Create project' }))
    await waitFor(() => expect(mocked.create).toHaveBeenCalled())
    expect(mocked.create.mock.calls[0][0]).toEqual({
      name: 'Thing',
      description: 'About it',
      slug: 'my-thing',
    })
  })

  it('validates the name client-side', async () => {
    const user = userEvent.setup()
    renderNew()
    await user.click(screen.getByRole('button', { name: 'Create project' }))
    expect(await screen.findByText('Project name is required')).toBeInTheDocument()
    expect(mocked.create).not.toHaveBeenCalled()
  })

  it('shows the server error (e.g. slug taken) and stays on the page', async () => {
    mocked.create.mockRejectedValue(apiError(409, 'Slug is already taken'))
    const user = userEvent.setup()
    renderNew()
    await user.type(screen.getByLabelText('Name'), 'Dup')
    await user.type(screen.getByLabelText('Public URL slug'), 'taken')
    await user.click(screen.getByRole('button', { name: 'Create project' }))
    expect(await screen.findByText('Slug is already taken')).toBeInTheDocument()
    expect(location()).toBe('/projects/new')
  })

  it('cancel goes back to the projects list', async () => {
    const user = userEvent.setup()
    renderNew()
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(location()).toBe('/projects')
  })
})
