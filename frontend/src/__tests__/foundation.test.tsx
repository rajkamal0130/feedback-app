import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import type { ReactNode } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import App from '@/App'
import { StatTile } from '@/components/common/StatTile'
import { tokenStorage } from '@/lib/tokenStorage'
import { getErrorMessage } from '@/services/api'
import type { ApiErrorBody } from '@/types'

// App routes are guarded by ProtectedRoute: render them as an authenticated user.
vi.mock('@/hooks/useAuth', () => ({
  useAuth: () => ({
    user: {
      id: 1,
      email: 'ada@example.com',
      full_name: 'Ada Lovelace',
      is_active: true,
      is_verified: true,
      is_admin: false,
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    },
    isLoading: false,
    isAuthenticated: true,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
    setUser: vi.fn(),
  }),
}))

function withProviders(ui: ReactNode, path: string) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

function axiosErrorWith(status: number, data: ApiErrorBody): AxiosError<ApiErrorBody> {
  const headers = new AxiosHeaders()
  const response: AxiosResponse<ApiErrorBody> = {
    data,
    status,
    statusText: '',
    headers,
    config: { headers },
  }
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', { headers }, null, response)
}

describe('tokenStorage', () => {
  it('stores and clears tokens', () => {
    tokenStorage.setTokens('a', 'r')
    expect(window.localStorage.getItem('fh_access_token')).toBe('a')
    expect(tokenStorage.getRefreshToken()).toBe('r')
    tokenStorage.clear()
    expect(tokenStorage.getAccessToken()).toBeNull()
  })
})

describe('getErrorMessage', () => {
  it('returns FastAPI string detail', () => {
    expect(getErrorMessage(axiosErrorWith(409, { detail: 'Slug already taken' }))).toBe('Slug already taken')
  })

  it('flattens validation errors', () => {
    const err = axiosErrorWith(422, {
      detail: [{ loc: ['body', 'email'], msg: 'invalid email', type: 'value_error' }],
    })
    expect(getErrorMessage(err)).toBe('email: invalid email')
  })

  it('handles plain errors and unknowns', () => {
    expect(getErrorMessage(new Error('boom'))).toBe('boom')
    expect(getErrorMessage(42)).toMatch(/something went wrong/i)
  })
})

describe('StatTile', () => {
  it('renders label, value and delta', () => {
    render(<StatTile label="Total feedback" value={128} delta={12.5} />)
    expect(screen.getByText('Total feedback')).toBeInTheDocument()
    expect(screen.getByText('128')).toBeInTheDocument()
    expect(screen.getByText('+12.5%')).toBeInTheDocument()
  })
})

describe('App routing', () => {
  it('renders the 404 page for unknown routes', async () => {
    render(withProviders(<App />, '/does-not-exist'))
    expect(await screen.findByText('Page not found')).toBeInTheDocument()
  })

  it('renders the dashboard inside the app layout', async () => {
    render(withProviders(<App />, '/dashboard'))
    // Two lazy chunks (AppLayout, then DashboardPage) resolve in sequence; under a
    // parallel test run the first transform can exceed the default 1s findBy timeout.
    expect(await screen.findByRole('heading', { level: 1 }, { timeout: 5000 })).toBeInTheDocument()
    expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument()
  })
})
