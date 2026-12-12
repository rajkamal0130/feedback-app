/**
 * AuthProvider edge cases: the api client's refresh-failure hook, failed session restore,
 * failed /me after login, register -> login, refreshUser, and useAuth outside a provider.
 */
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, render, renderHook, screen } from '@testing-library/react'
import { useEffect } from 'react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider } from '@/context/AuthContext'
import { useAuth } from '@/hooks/useAuth'
import { tokenStorage } from '@/lib/tokenStorage'
import { setAuthFailureHandler } from '@/services/api'
import { authService } from '@/services/authService'

import { testUser } from './testUtils'

vi.mock('@/services/authService', () => ({
  authService: {
    register: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
    me: vi.fn(),
  },
}))

vi.mock('@/services/api', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/services/api')>()),
  setAuthFailureHandler: vi.fn(),
}))

const mocked = vi.mocked(authService)
const registerHandler = vi.mocked(setAuthFailureHandler)
const captured: { current: ReturnType<typeof useAuth> | null } = { current: null }

function Probe() {
  const auth = useAuth()
  useEffect(() => {
    captured.current = auth
  })
  if (auth.isLoading) return <p>loading</p>
  return <p>{auth.user ? `user:${auth.user.email}` : 'anonymous'}</p>
}

function renderProvider(queryClient = new QueryClient()) {
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <AuthProvider>
          <Probe />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

/** The most recently registered (non-null) failure handler. */
function currentFailureHandler(): () => void {
  const handlers = registerHandler.mock.calls.map(([h]) => h).filter((h) => h !== null)
  const handler = handlers[handlers.length - 1]
  if (!handler) throw new Error('AuthProvider did not register an auth failure handler')
  return handler
}

describe('AuthProvider refresh-failure handling', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    captured.current = null
  })

  it('clears the user and the query cache when the api client gives up refreshing', async () => {
    tokenStorage.setTokens('access', 'refresh')
    mocked.me.mockResolvedValue(testUser)
    const queryClient = new QueryClient()
    queryClient.setQueryData(['projects'], [{ id: 1 }])
    renderProvider(queryClient)
    expect(await screen.findByText(`user:${testUser.email}`)).toBeInTheDocument()

    act(() => currentFailureHandler()())

    expect(screen.getByText('anonymous')).toBeInTheDocument()
    expect(captured.current?.isAuthenticated).toBe(false)
    expect(queryClient.getQueryData(['projects'])).toBeUndefined()
  })

  it('unregisters the handler on unmount', () => {
    const { unmount } = renderProvider()
    expect(registerHandler).toHaveBeenCalledWith(expect.any(Function))
    unmount()
    expect(registerHandler).toHaveBeenLastCalledWith(null)
  })

  it('drops stored tokens when restoring the session fails', async () => {
    tokenStorage.setTokens('stale', 'stale-refresh')
    mocked.me.mockRejectedValue(new Error('401'))
    renderProvider()
    expect(screen.getByText('loading')).toBeInTheDocument()
    expect(await screen.findByText('anonymous')).toBeInTheDocument()
    expect(tokenStorage.hasTokens()).toBe(false)
  })

  it('does not keep tokens when /me fails right after login', async () => {
    mocked.login.mockResolvedValue({ access_token: 'a', refresh_token: 'r', token_type: 'bearer' })
    mocked.me.mockRejectedValue(new Error('boom'))
    renderProvider()
    await expect(
      act(async () => {
        await captured.current?.login('ada@example.com', 'secret123')
      }),
    ).rejects.toThrow('boom')
    expect(tokenStorage.hasTokens()).toBe(false)
    expect(screen.getByText('anonymous')).toBeInTheDocument()
  })

  it('register creates the account and then logs in', async () => {
    mocked.register.mockResolvedValue(testUser)
    mocked.login.mockResolvedValue({ access_token: 'a', refresh_token: 'r', token_type: 'bearer' })
    mocked.me.mockResolvedValue(testUser)
    renderProvider()
    await act(async () => {
      await captured.current?.register({
        email: 'ada@example.com',
        password: 'secret123',
        full_name: 'Ada',
      })
    })
    expect(mocked.register).toHaveBeenCalledTimes(1)
    expect(mocked.login).toHaveBeenCalledWith({ email: 'ada@example.com', password: 'secret123' })
    expect(screen.getByText(`user:${testUser.email}`)).toBeInTheDocument()
  })

  it('refreshUser returns null without tokens and reloads the user with them', async () => {
    renderProvider()
    let result: unknown
    await act(async () => {
      result = await captured.current?.refreshUser()
    })
    expect(result).toBeNull()
    expect(mocked.me).not.toHaveBeenCalled()

    tokenStorage.setTokens('a', 'r')
    mocked.me.mockResolvedValue({ ...testUser, full_name: 'Renamed' })
    await act(async () => {
      result = await captured.current?.refreshUser()
    })
    expect(result).toMatchObject({ full_name: 'Renamed' })
  })

  it('useAuth throws outside an AuthProvider', () => {
    const spy = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    expect(() => renderHook(() => useAuth())).toThrow('useAuth must be used within an AuthProvider')
    spy.mockRestore()
  })
})
