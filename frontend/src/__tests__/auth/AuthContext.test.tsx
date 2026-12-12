import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, screen, waitFor } from '@testing-library/react'
import { useEffect } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider } from '@/context/AuthContext'
import { useAuth } from '@/hooks/useAuth'
import { tokenStorage } from '@/lib/tokenStorage'
import { authService } from '@/services/authService'

import { testUser } from './testUtils'

vi.mock('@/services/authService', () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
    me: vi.fn(),
    updateMe: vi.fn(),
    changePassword: vi.fn(),
  },
}))

const mocked = vi.mocked(authService)

const captured: { current: ReturnType<typeof useAuth> | null } = { current: null }

function Probe() {
  const auth = useAuth()
  useEffect(() => {
    captured.current = auth
  })
  if (auth.isLoading) return <p>loading</p>
  return <p>{auth.user ? `user:${auth.user.email}` : 'anonymous'}</p>
}

function renderProvider() {
  const queryClient = new QueryClient()
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/home']}>
        <AuthProvider>
          <Routes>
            <Route path="/home" element={<Probe />} />
            <Route path="/login" element={<p>login screen</p>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('AuthProvider', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    captured.current = null
  })

  it('restores the session from stored tokens on mount', async () => {
    tokenStorage.setTokens('access', 'refresh')
    mocked.me.mockResolvedValue(testUser)
    renderProvider()

    expect(await screen.findByText(`user:${testUser.email}`)).toBeInTheDocument()
  })

  it('logs in, stores tokens, then logs out and clears them', async () => {
    mocked.login.mockResolvedValue({ access_token: 'a1', refresh_token: 'r1', token_type: 'bearer' })
    mocked.me.mockResolvedValue(testUser)
    mocked.logout.mockRejectedValue(new Error('network down'))
    renderProvider()

    expect(screen.getByText('anonymous')).toBeInTheDocument()

    await act(async () => {
      await captured.current?.login('ada@example.com', 'secret123')
    })
    expect(mocked.login).toHaveBeenCalledWith({ email: 'ada@example.com', password: 'secret123' })
    expect(tokenStorage.getRefreshToken()).toBe('r1')
    expect(screen.getByText(`user:${testUser.email}`)).toBeInTheDocument()

    await act(async () => {
      await captured.current?.logout()
    })
    expect(mocked.logout).toHaveBeenCalledWith('r1')
    expect(tokenStorage.hasTokens()).toBe(false)
    await waitFor(() => expect(screen.getByText('login screen')).toBeInTheDocument())
  })
})
