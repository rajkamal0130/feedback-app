import axios, {
  AxiosError,
  AxiosHeaders,
  isAxiosError,
  type AxiosInstance,
  type InternalAxiosRequestConfig,
} from 'axios'

import { API_BASE_URL } from '@/lib/env'
import { tokenStorage } from '@/lib/tokenStorage'
import type { ApiErrorBody, TokenResponse } from '@/types'

/** Paths that must never trigger the refresh-and-retry flow. */
const AUTH_PATHS_WITHOUT_REFRESH = ['/auth/login', '/auth/register', '/auth/refresh']

interface RetriableRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
}

/** Main API client. Base URL = `${VITE_API_URL}/api/v1`. */
export const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
})

/** Bare client used only for the refresh call (no interceptors → no loops). */
const refreshClient: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  headers: { 'Content-Type': 'application/json' },
})

// ---------------------------------------------------------------------------
// Auth failure hook (AuthContext can register to clear its user state)
// ---------------------------------------------------------------------------

type AuthFailureHandler = () => void

let authFailureHandler: AuthFailureHandler | null = null

/**
 * Register a callback invoked when a token refresh fails (session expired).
 * Pass `null` to unregister. When no handler is set, the client redirects
 * to `/login` itself.
 */
export function setAuthFailureHandler(handler: AuthFailureHandler | null): void {
  authFailureHandler = handler
}

function handleAuthFailure(): void {
  tokenStorage.clear()
  if (authFailureHandler) {
    authFailureHandler()
  }
  const { pathname } = window.location
  if (pathname !== '/login' && pathname !== '/register' && !pathname.startsWith('/f/')) {
    window.location.assign('/login')
  }
}

// ---------------------------------------------------------------------------
// Request interceptor: attach bearer token
// ---------------------------------------------------------------------------

api.interceptors.request.use((config) => {
  const token = tokenStorage.getAccessToken()
  if (token) {
    const headers = AxiosHeaders.from(config.headers)
    headers.set('Authorization', `Bearer ${token}`)
    config.headers = headers
  }
  return config
})

// ---------------------------------------------------------------------------
// Response interceptor: refresh once on 401, queue concurrent requests
// ---------------------------------------------------------------------------

let refreshPromise: Promise<string> | null = null

/** Cross-tab lock name: only one tab at a time may rotate the refresh token. */
const REFRESH_LOCK_NAME = 'fh-refresh'

/** Web Locks API when available (all modern browsers; absent in jsdom/old Safari). */
function getLockManager(): LockManager | null {
  if (typeof navigator === 'undefined') return null
  const { locks } = navigator as Navigator & { locks?: LockManager }
  return locks && typeof locks.request === 'function' ? locks : null
}

/**
 * If another tab rotated the tokens since `usedRefreshToken` was read, return the
 * access token it stored (so this tab can reuse it); otherwise `null`.
 */
function tokenRotatedElsewhere(usedRefreshToken: string): string | null {
  const currentRefresh = tokenStorage.getRefreshToken()
  const currentAccess = tokenStorage.getAccessToken()
  if (currentRefresh && currentAccess && currentRefresh !== usedRefreshToken) return currentAccess
  return null
}

/**
 * Exchange `usedRefreshToken` for a new token pair. Refresh tokens rotate (single use),
 * so if the call fails because another tab already used it, fall back to the tokens
 * that tab wrote to shared storage instead of logging the user out.
 */
async function performRefresh(usedRefreshToken: string): Promise<string> {
  // Re-read inside the lock: a tab that held it before us may have already rotated.
  const alreadyRotated = tokenRotatedElsewhere(usedRefreshToken)
  if (alreadyRotated) return alreadyRotated

  const refreshToken = tokenStorage.getRefreshToken() ?? usedRefreshToken
  try {
    const { data } = await refreshClient.post<TokenResponse>('/auth/refresh', {
      refresh_token: refreshToken,
    })
    tokenStorage.setTokens(data.access_token, data.refresh_token)
    return data.access_token
  } catch (err: unknown) {
    const rotated = tokenRotatedElsewhere(refreshToken)
    if (rotated) return rotated
    throw err
  }
}

/** Refresh the access token. Concurrent callers share a single in-flight request. */
export function refreshAccessToken(): Promise<string> {
  if (refreshPromise) return refreshPromise

  const refreshToken = tokenStorage.getRefreshToken()
  if (!refreshToken) {
    return Promise.reject(new Error('No refresh token available'))
  }

  const locks = getLockManager()
  const run = locks
    ? locks.request(REFRESH_LOCK_NAME, () => performRefresh(refreshToken))
    : performRefresh(refreshToken)

  refreshPromise = run.finally(() => {
    refreshPromise = null
  })

  return refreshPromise
}

function isAuthPath(url: string | undefined): boolean {
  if (!url) return false
  return AUTH_PATHS_WITHOUT_REFRESH.some((path) => url.includes(path))
}

api.interceptors.response.use(
  (response) => response,
  async (error: unknown) => {
    if (!isAxiosError(error)) return Promise.reject(error)

    const original = error.config as RetriableRequestConfig | undefined
    const status = error.response?.status

    if (status !== 401 || !original || original._retry || isAuthPath(original.url)) {
      return Promise.reject(error)
    }

    if (!tokenStorage.getRefreshToken()) {
      handleAuthFailure()
      return Promise.reject(error)
    }

    original._retry = true

    try {
      const newAccessToken = await refreshAccessToken()
      const headers = AxiosHeaders.from(original.headers)
      headers.set('Authorization', `Bearer ${newAccessToken}`)
      original.headers = headers
      return api(original)
    } catch (refreshError: unknown) {
      handleAuthFailure()
      return Promise.reject(refreshError)
    }
  },
)

// ---------------------------------------------------------------------------
// Error helper
// ---------------------------------------------------------------------------

/** Convert any thrown value (usually an AxiosError from FastAPI) into a readable message. */
export function getErrorMessage(err: unknown): string {
  if (isAxiosError(err)) {
    const axiosErr = err as AxiosError<ApiErrorBody>
    const detail = axiosErr.response?.data?.detail
    if (typeof detail === 'string' && detail.length > 0) return detail
    if (Array.isArray(detail) && detail.length > 0) {
      return detail
        .map((item) => {
          const field = item.loc.filter((part) => part !== 'body').join('.')
          return field ? `${field}: ${item.msg}` : item.msg
        })
        .join('; ')
    }
    const status = axiosErr.response?.status
    if (status === 429) return 'Too many requests. Please wait a moment and try again.'
    if (status === 401) return 'Your session has expired. Please log in again.'
    if (status === 403) return 'You do not have permission to do that.'
    if (status === 404) return 'The requested resource was not found.'
    if (status !== undefined && status >= 500) return 'Server error. Please try again later.'
    if (!axiosErr.response) return 'Network error. Check your connection and try again.'
    return axiosErr.message
  }
  if (err instanceof Error) return err.message
  if (typeof err === 'string') return err
  return 'Something went wrong. Please try again.'
}

/**
 * Like {@link getErrorMessage}, but also understands error bodies delivered as a Blob
 * (requests made with `responseType: 'blob'`, e.g. CSV export), whose JSON `detail`
 * is otherwise unreadable.
 */
export async function getErrorMessageAsync(err: unknown): Promise<string> {
  if (isAxiosError(err) && err.response?.data instanceof Blob) {
    try {
      const text = await err.response.data.text()
      const parsed: unknown = JSON.parse(text)
      if (parsed && typeof parsed === 'object' && 'detail' in parsed) {
        const detail = (parsed as ApiErrorBody).detail
        const asJsonError = new AxiosError<ApiErrorBody>(
          err.message,
          err.code,
          err.config,
          err.request,
          { ...err.response, data: { detail } },
        )
        return getErrorMessage(asJsonError)
      }
    } catch {
      // Not JSON (or unreadable): fall through to the status-based message.
    }
    return getErrorMessage(
      new AxiosError(err.message, err.code, err.config, err.request, { ...err.response, data: {} }),
    )
  }
  return getErrorMessage(err)
}

export default api
