import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { adminService } from '@/services/adminService'
import type { AdminStats, AdminUserUpdate, AdminUsersParams, Page, User } from '@/types'

/** Query key factory for admin queries. */
export const adminKeys = {
  all: ['admin'] as const,
  users: (params: AdminUsersParams) =>
    ['admin', 'users', params.q ?? '', params.page ?? 1, params.page_size ?? null] as const,
  usersAll: ['admin', 'users'] as const,
  stats: ['admin', 'stats'] as const,
}

/** Paginated, searchable user list (admin only). */
export function useAdminUsers(params: AdminUsersParams) {
  return useQuery<Page<User>>({
    queryKey: adminKeys.users(params),
    queryFn: () => adminService.listUsers(params),
    placeholderData: keepPreviousData,
  })
}

export interface UpdateAdminUserVariables {
  id: number
  data: AdminUserUpdate
}

/** Toggle a user's is_active / is_admin flags. */
export function useUpdateAdminUser() {
  const queryClient = useQueryClient()
  return useMutation<User, unknown, UpdateAdminUserVariables>({
    mutationFn: ({ id, data }) => adminService.updateUser(id, data),
    onSuccess: (updated) => {
      queryClient.setQueriesData<Page<User>>({ queryKey: adminKeys.usersAll }, (old) =>
        old ? { ...old, items: old.items.map((u) => (u.id === updated.id ? updated : u)) } : old,
      )
      void queryClient.invalidateQueries({ queryKey: adminKeys.usersAll })
      void queryClient.invalidateQueries({ queryKey: adminKeys.stats })
    },
  })
}

/** Platform-wide totals and signups per day. */
export function useAdminStats() {
  return useQuery<AdminStats>({
    queryKey: adminKeys.stats,
    queryFn: adminService.stats,
  })
}
