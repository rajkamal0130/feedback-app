const rawApiUrl: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

/** Backend origin, without trailing slash. */
export const API_URL = rawApiUrl.replace(/\/+$/, '')

/** Base URL for all versioned API calls. */
export const API_BASE_URL = `${API_URL}/api/v1`
