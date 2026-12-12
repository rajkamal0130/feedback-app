import { useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useEffect,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from 'react'
import { useNavigate } from 'react-router-dom'

import { tokenStorage } from '@/lib/tokenStorage'
import { setAuthFailureHandler } from '@/services/api'
import { authService } from '@/services/authService'
import type { RegisterRequest, User } from '@/types'

export interface AuthContextValue {
  user: User | null
  isLoading: boolean
  isAuthenticated: boolean
  /** Log in with email/password, store tokens and load the current user. */
  login: (email: string, password: string) => Promise<User>
  /** Create an account, then log in with the same credentials. */
  register: (data: RegisterRequest) => Promise<User>
  /** Revoke the refresh token (best effort), clear local state and go to /login. */
  logout: () => Promise<void>
  /** Re-fetch the current user from the API. */
  refreshUser: () => Promise<User | null>
  setUser: Dispatch<SetStateAction<User | null>>
}

// eslint-disable-next-line react-refresh/only-export-components
export const AuthContext = createContext<AuthContextValue | undefined>(undefined)

export function AuthProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [user, setUser] = useState<User | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(() => tokenStorage.hasTokens())

  // Restore the session on mount.
  useEffect(() => {
    if (!tokenStorage.hasTokens()) return
    let cancelled = false
    authService
      .me()
      .then((me) => {
        if (!cancelled) setUser(me)
      })
      .catch(() => {
        if (!cancelled) {
          tokenStorage.clear()
          setUser(null)
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // Clear the user when the API client gives up on refreshing the session.
  useEffect(() => {
    setAuthFailureHandler(() => {
      setUser(null)
      queryClient.clear()
    })
    return () => setAuthFailureHandler(null)
  }, [queryClient])

  const login = useCallback(async (email: string, password: string): Promise<User> => {
    const tokens = await authService.login({ email, password })
    tokenStorage.setTokens(tokens.access_token, tokens.refresh_token)
    try {
      const me = await authService.me()
      setUser(me)
      return me
    } catch (err: unknown) {
      tokenStorage.clear()
      throw err
    }
  }, [])

  const register = useCallback(
    async (data: RegisterRequest): Promise<User> => {
      await authService.register(data)
      return login(data.email, data.password)
    },
    [login],
  )

  const logout = useCallback(async (): Promise<void> => {
    const refreshToken = tokenStorage.getRefreshToken()
    if (refreshToken) {
      try {
        await authService.logout(refreshToken)
      } catch {
        // Ignore: the session is cleared locally regardless.
      }
    }
    tokenStorage.clear()
    setUser(null)
    queryClient.clear()
    navigate('/login', { replace: true })
  }, [navigate, queryClient])

  const refreshUser = useCallback(async (): Promise<User | null> => {
    if (!tokenStorage.hasTokens()) {
      setUser(null)
      return null
    }
    const me = await authService.me()
    setUser(me)
    return me
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: user !== null,
      login,
      register,
      logout,
      refreshUser,
      setUser,
    }),
    [user, isLoading, login, register, logout, refreshUser],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
