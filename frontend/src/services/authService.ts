import api from '@/services/api'
import type {
  ChangePasswordRequest,
  LoginRequest,
  MessageResponse,
  RegisterRequest,
  TokenResponse,
  UpdateProfileRequest,
  User,
} from '@/types'

export const authService = {
  register: async (data: RegisterRequest): Promise<User> =>
    (await api.post<User>('/auth/register', data)).data,
  login: async (data: LoginRequest): Promise<TokenResponse> =>
    (await api.post<TokenResponse>('/auth/login', data)).data,
  logout: async (refreshToken: string): Promise<MessageResponse> =>
    (await api.post<MessageResponse>('/auth/logout', { refresh_token: refreshToken })).data,
  me: async (): Promise<User> => (await api.get<User>('/auth/me')).data,
  updateMe: async (data: UpdateProfileRequest): Promise<User> =>
    (await api.put<User>('/auth/me', data)).data,
  changePassword: async (data: ChangePasswordRequest): Promise<MessageResponse> =>
    (await api.put<MessageResponse>('/auth/me/password', data)).data,
}
