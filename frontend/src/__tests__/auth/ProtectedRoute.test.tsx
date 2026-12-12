import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import { AdminRoute } from '@/components/auth/AdminRoute'
import { ProtectedRoute } from '@/components/auth/ProtectedRoute'
import { PublicOnlyRoute } from '@/components/auth/PublicOnlyRoute'
import { useAuth } from '@/hooks/useAuth'

import { makeAuth, testUser } from './testUtils'

vi.mock('@/hooks/useAuth', () => ({ useAuth: vi.fn() }))

const mockedUseAuth = vi.mocked(useAuth)

function LoginProbe() {
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? 'none'
  return <p>Login page (from: {from})</p>
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route element={<PublicOnlyRoute />}>
          <Route path="/login" element={<LoginProbe />} />
        </Route>
        <Route element={<ProtectedRoute />}>
          <Route path="/dashboard" element={<p>Dashboard content</p>} />
          <Route path="/projects" element={<p>Projects content</p>} />
          <Route element={<AdminRoute />}>
            <Route path="/admin" element={<p>Admin content</p>} />
          </Route>
        </Route>
      </Routes>
    </MemoryRouter>,
  )
}

describe('ProtectedRoute', () => {
  it('redirects unauthenticated users to /login with state.from', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: null }))
    renderAt('/projects?tab=1')

    expect(screen.getByText('Login page (from: /projects?tab=1)')).toBeInTheDocument()
    expect(screen.queryByText('Projects content')).not.toBeInTheDocument()
  })

  it('shows a loading skeleton while the session is being restored', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: null, isLoading: true }))
    renderAt('/projects')

    expect(screen.getByRole('status', { name: 'Loading' })).toBeInTheDocument()
    expect(screen.queryByText(/Login page/)).not.toBeInTheDocument()
  })

  it('renders the route for authenticated users', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: testUser }))
    renderAt('/projects')

    expect(screen.getByText('Projects content')).toBeInTheDocument()
  })
})

describe('AdminRoute', () => {
  it('sends non-admins to /dashboard', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: testUser }))
    renderAt('/admin')

    expect(screen.getByText('Dashboard content')).toBeInTheDocument()
  })

  it('renders admin routes for admins', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: { ...testUser, is_admin: true } }))
    renderAt('/admin')

    expect(screen.getByText('Admin content')).toBeInTheDocument()
  })
})

describe('PublicOnlyRoute', () => {
  it('sends logged-in users away from /login', () => {
    mockedUseAuth.mockReturnValue(makeAuth({ user: testUser }))
    renderAt('/login')

    expect(screen.getByText('Dashboard content')).toBeInTheDocument()
  })
})
