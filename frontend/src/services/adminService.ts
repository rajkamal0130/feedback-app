import api from '@/services/api'
import type { AdminStats, AdminUserUpdate, AdminUsersParams, Page, User } from '@/types'

export const adminService = {
  listUsers: async (params: AdminUsersParams = {}): Promise<Page<User>> =>
    (await api.get<Page<User>>('/admin/users', { params })).data,
  updateUser: async (id: number, data: AdminUserUpdate): Promise<User> =>
    (await api.put<User>(`/admin/users/${id}`, data)).data,
  stats: async (): Promise<AdminStats> => (await api.get<AdminStats>('/admin/stats')).data,
}
