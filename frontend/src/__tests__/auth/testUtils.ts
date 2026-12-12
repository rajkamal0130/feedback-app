import { vi } from 'vitest'

import type { AuthContextValue } from '@/context/AuthContext'
import type { User } from '@/types'

export const testUser: User = {
  id: 1,
  email: 'ada@example.com',
  full_name: 'Ada Lovelace',
  is_active: true,
  is_verified: true,
  is_admin: false,
  created_at: '2026-01-01T00:00:00Z',
  updated_at: '2026-01-01T00:00:00Z',
}

/** Build a fake auth context value; override any field per test. */
export function makeAuth(overrides: Partial<AuthContextValue> = {}): AuthContextValue {
  const user = overrides.user !== undefined ? overrides.user : null
  return {
    user,
    isLoading: false,
    isAuthenticated: user !== null,
    login: vi.fn<AuthContextValue['login']>().mockResolvedValue(testUser),
    register: vi.fn<AuthContextValue['register']>().mockResolvedValue(testUser),
    logout: vi.fn<AuthContextValue['logout']>().mockResolvedValue(undefined),
    refreshUser: vi.fn<AuthContextValue['refreshUser']>().mockResolvedValue(testUser),
    setUser: vi.fn(),
    ...overrides,
  }
}
