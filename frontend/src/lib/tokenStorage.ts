/** Small localStorage-backed store for JWT access/refresh tokens. */

export const ACCESS_TOKEN_KEY = 'fh_access_token'
export const REFRESH_TOKEN_KEY = 'fh_refresh_token'

function safeGet(key: string): string | null {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

function safeSet(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value)
  } catch {
    // Storage unavailable (private mode / quota) — tokens live for this tab only.
  }
}

function safeRemove(key: string): void {
  try {
    window.localStorage.removeItem(key)
  } catch {
    // ignore
  }
}

export const tokenStorage = {
  getAccessToken(): string | null {
    return safeGet(ACCESS_TOKEN_KEY)
  },
  getRefreshToken(): string | null {
    return safeGet(REFRESH_TOKEN_KEY)
  },
  setTokens(accessToken: string, refreshToken: string): void {
    safeSet(ACCESS_TOKEN_KEY, accessToken)
    safeSet(REFRESH_TOKEN_KEY, refreshToken)
  },
  clear(): void {
    safeRemove(ACCESS_TOKEN_KEY)
    safeRemove(REFRESH_TOKEN_KEY)
  },
  hasTokens(): boolean {
    return safeGet(ACCESS_TOKEN_KEY) !== null
  },
}
