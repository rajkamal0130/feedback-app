import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

import type { AuthContextValue } from '@/context/AuthContext'
import AdminUsersPage from '@/pages/AdminUsersPage'
import { adminService } from '@/services/adminService'
import type { User } from '@/types'

function makeUser(id: number, email: string, extra: Partial<User> = {}): User {
  return {
    id,
    email,
    full_name: `User ${id}`,
    is_active: true,
    is_verified: true,
    is_admin: false,
    created_at: '2026-01-05T10:00:00Z',
    updated_at: '2026-01-05T10:00:00Z',
    ...extra,
  }
}

const me = makeUser(1, 'admin@example.com', { is_admin: true })
const other = makeUser(2, 'jane@example.com')

vi.mock('@/hooks/useAuth', () => ({
  useAuth: (): Partial<AuthContextValue> => ({ user: me, isAuthenticated: true, isLoading: false }),
}))

vi.mock('@/services/adminService', () => ({
  adminService: { listUsers: vi.fn(), updateUser: vi.fn(), stats: vi.fn() },
}))

describe('AdminUsersPage', () => {
  it('disables the Active and Admin toggles on your own row only', async () => {
    vi.mocked(adminService.listUsers).mockResolvedValue({ items: [me, other], total: 2, page: 1, page_size: 20 })
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={client}>
        <MemoryRouter>
          <AdminUsersPage />
        </MemoryRouter>
      </QueryClientProvider>,
    )

    expect(await screen.findByRole('switch', { name: 'Active: admin@example.com' })).toBeDisabled()
    expect(screen.getByRole('switch', { name: 'Admin: admin@example.com' })).toBeDisabled()
    expect(screen.getByRole('switch', { name: 'Active: jane@example.com' })).toBeEnabled()
    expect(screen.getByRole('switch', { name: 'Admin: jane@example.com' })).toBeEnabled()
    expect(screen.getByText('(you)')).toBeInTheDocument()
  })
})
