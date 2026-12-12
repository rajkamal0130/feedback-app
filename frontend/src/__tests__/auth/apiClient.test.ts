/**
 * api.ts: bearer header, 401 -> refresh -> retry, single shared refresh for concurrent
 * requests, failure handling and error messages. Uses a fake axios adapter (no network).
 */
import axios, {
  AxiosError,
  AxiosHeaders,
  type AxiosAdapter,
  type AxiosResponse,
  type InternalAxiosRequestConfig,
} from 'axios'
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'

import { tokenStorage } from '@/lib/tokenStorage'

type Handler = (config: InternalAxiosRequestConfig) => Promise<AxiosResponse>

const calls: InternalAxiosRequestConfig[] = []
let handler: Handler = () => Promise.reject(new Error('no handler'))

// Installed on axios.defaults BEFORE api.ts is imported, so both `api` and the private
// `refreshClient` (created with axios.create at import time) use it.
const fakeAdapter: AxiosAdapter = (config) => {
  // Snapshot: the interceptor re-sends (and mutates) the same config object on retry.
  calls.push({ ...config, headers: new AxiosHeaders(AxiosHeaders.from(config.headers).toJSON()) })
  return handler(config)
}

function respond(config: InternalAxiosRequestConfig, status: number, data: unknown = {}) {
  const response: AxiosResponse = {
    status,
    statusText: String(status),
    data,
    headers: {},
    config,
  }
  if (status >= 400) {
    return Promise.reject(
      new AxiosError(`HTTP ${status}`, String(status), config, undefined, response),
    )
  }
  return Promise.resolve(response)
}

function authHeader(config: InternalAxiosRequestConfig): string | undefined {
  const value = AxiosHeaders.from(config.headers).get('Authorization')
  return typeof value === 'string' ? value : undefined
}

function refreshCalls() {
  return calls.filter((c) => c.url === '/auth/refresh')
}

let apiModule: typeof import('@/services/api')

beforeAll(async () => {
  axios.defaults.adapter = fakeAdapter
  apiModule = await import('@/services/api')
})

beforeEach(() => {
  calls.length = 0
  window.history.replaceState({}, '', '/f/acme') // a public page: no hard redirect in jsdom
})

afterEach(() => {
  apiModule.setAuthFailureHandler(null)
})

describe('api client', () => {
  it('attaches the stored access token', async () => {
    tokenStorage.setTokens('access-1', 'refresh-1')
    handler = (config) => respond(config, 200, { ok: true })
    const { data } = await apiModule.api.get('/projects')
    expect(data).toEqual({ ok: true })
    expect(authHeader(calls[0])).toBe('Bearer access-1')
    expect(calls[0].baseURL).toMatch(/\/api\/v1$/)
  })

  it('sends no Authorization header when logged out', async () => {
    handler = (config) => respond(config, 200)
    await apiModule.api.get('/public/acme')
    expect(authHeader(calls[0])).toBeUndefined()
  })

  it('refreshes on 401 and retries the original request with the new token', async () => {
    tokenStorage.setTokens('expired', 'refresh-1')
    handler = (config) => {
      if (config.url === '/auth/refresh') {
        expect(JSON.parse(config.data as string)).toEqual({ refresh_token: 'refresh-1' })
        return respond(config, 200, { access_token: 'fresh', refresh_token: 'refresh-2' })
      }
      return authHeader(config) === 'Bearer fresh'
        ? respond(config, 200, { id: 1 })
        : respond(config, 401, { detail: 'Token has expired' })
    }

    const { data } = await apiModule.api.get('/auth/me')
    expect(data).toEqual({ id: 1 })
    expect(calls.map((c) => c.url)).toEqual(['/auth/me', '/auth/refresh', '/auth/me'])
    expect(tokenStorage.getAccessToken()).toBe('fresh')
    expect(tokenStorage.getRefreshToken()).toBe('refresh-2')
  })

  it('queues concurrent 401s behind a single refresh request', async () => {
    tokenStorage.setTokens('expired', 'refresh-1')
    let releaseRefresh: () => void = () => undefined
    const refreshGate = new Promise<void>((resolve) => {
      releaseRefresh = resolve
    })
    handler = async (config) => {
      if (config.url === '/auth/refresh') {
        await refreshGate
        return respond(config, 200, { access_token: 'fresh', refresh_token: 'refresh-2' })
      }
      return authHeader(config) === 'Bearer fresh'
        ? respond(config, 200, { url: config.url })
        : respond(config, 401)
    }

    const pending = Promise.all([
      apiModule.api.get('/projects'),
      apiModule.api.get('/dashboard/overview'),
      apiModule.api.get('/feedback/1'),
    ])
    await vi.waitFor(() => expect(refreshCalls()).toHaveLength(1))
    releaseRefresh()
    const results = await pending

    expect(results.map((r) => r.data)).toEqual([
      { url: '/projects' },
      { url: '/dashboard/overview' },
      { url: '/feedback/1' },
    ])
    expect(refreshCalls()).toHaveLength(1)
    const retried = calls.filter((c) => c.url !== '/auth/refresh' && authHeader(c) === 'Bearer fresh')
    expect(retried).toHaveLength(3)
  })

  it('clears the session and notifies the auth failure handler when refresh fails', async () => {
    tokenStorage.setTokens('expired', 'revoked')
    const onFailure = vi.fn()
    apiModule.setAuthFailureHandler(onFailure)
    handler = (config) =>
      config.url === '/auth/refresh' ? respond(config, 401) : respond(config, 401)

    await expect(apiModule.api.get('/projects')).rejects.toBeInstanceOf(AxiosError)
    expect(onFailure).toHaveBeenCalledTimes(1)
    expect(tokenStorage.getAccessToken()).toBeNull()
    expect(tokenStorage.getRefreshToken()).toBeNull()
    expect(refreshCalls()).toHaveLength(1)
  })

  it('reuses tokens another tab rotated when this refresh is rejected', async () => {
    tokenStorage.setTokens('expired', 'refresh-1')
    const onFailure = vi.fn()
    apiModule.setAuthFailureHandler(onFailure)
    handler = (config) => {
      if (config.url === '/auth/refresh') {
        // Another tab won the race: it rotated refresh-1 and stored the new pair.
        tokenStorage.setTokens('other-tab-access', 'refresh-2')
        return respond(config, 401, { detail: 'Refresh token has been revoked' })
      }
      return authHeader(config) === 'Bearer other-tab-access'
        ? respond(config, 200, { ok: true })
        : respond(config, 401)
    }

    const { data } = await apiModule.api.get('/projects')
    expect(data).toEqual({ ok: true })
    expect(calls.map((c) => c.url)).toEqual(['/projects', '/auth/refresh', '/projects'])
    expect(onFailure).not.toHaveBeenCalled()
    expect(tokenStorage.getAccessToken()).toBe('other-tab-access')
    expect(tokenStorage.getRefreshToken()).toBe('refresh-2')
  })

  it('skips the refresh call when another tab rotated tokens while waiting for the lock', async () => {
    tokenStorage.setTokens('expired', 'refresh-1')
    const request = vi.fn((_name: string, callback: () => Promise<string>) => {
      // Simulate the other tab finishing its refresh while we waited for the lock.
      tokenStorage.setTokens('other-tab-access', 'refresh-2')
      return callback()
    })
    Object.defineProperty(window.navigator, 'locks', { value: { request }, configurable: true })
    handler = (config) =>
      authHeader(config) === 'Bearer other-tab-access'
        ? respond(config, 200, { ok: true })
        : respond(config, 401)

    try {
      const { data } = await apiModule.api.get('/projects')
      expect(data).toEqual({ ok: true })
      expect(request).toHaveBeenCalledWith('fh-refresh', expect.any(Function))
      expect(refreshCalls()).toHaveLength(0)
      expect(tokenStorage.getRefreshToken()).toBe('refresh-2')
    } finally {
      Reflect.deleteProperty(window.navigator, 'locks')
    }
  })

  it('does not try to refresh without a refresh token', async () => {
    window.localStorage.setItem('fh_access_token', 'only-access')
    const onFailure = vi.fn()
    apiModule.setAuthFailureHandler(onFailure)
    handler = (config) => respond(config, 401)

    await expect(apiModule.api.get('/projects')).rejects.toMatchObject({ response: { status: 401 } })
    expect(refreshCalls()).toHaveLength(0)
    expect(onFailure).toHaveBeenCalledTimes(1)
    expect(tokenStorage.getAccessToken()).toBeNull()
  })

  it.each(['/auth/login', '/auth/register', '/auth/refresh'])(
    'never refreshes for %s',
    async (url) => {
      tokenStorage.setTokens('a', 'r')
      handler = (config) => respond(config, 401, { detail: 'Invalid email or password' })
      await expect(apiModule.api.post(url, {})).rejects.toBeInstanceOf(AxiosError)
      expect(calls).toHaveLength(1)
      expect(tokenStorage.getRefreshToken()).toBe('r')
    },
  )

  it('retries only once when the retried request is still unauthorized', async () => {
    tokenStorage.setTokens('expired', 'refresh-1')
    handler = (config) =>
      config.url === '/auth/refresh'
        ? respond(config, 200, { access_token: 'fresh', refresh_token: 'refresh-2' })
        : respond(config, 401)
    await expect(apiModule.api.get('/admin/stats')).rejects.toBeInstanceOf(AxiosError)
    expect(calls.map((c) => c.url)).toEqual(['/admin/stats', '/auth/refresh', '/admin/stats'])
  })

  it('passes non-401 errors straight through', async () => {
    tokenStorage.setTokens('a', 'r')
    handler = (config) => respond(config, 403, { detail: 'Admin privileges required' })
    await expect(apiModule.api.get('/admin/users')).rejects.toMatchObject({
      response: { status: 403 },
    })
    expect(refreshCalls()).toHaveLength(0)
  })

  it('refreshAccessToken rejects when there is no refresh token', async () => {
    await expect(apiModule.refreshAccessToken()).rejects.toThrow('No refresh token available')
  })
})

describe('getErrorMessage', () => {
  function err(status: number | undefined, data: unknown = {}): AxiosError {
    const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig
    const response =
      status === undefined
        ? undefined
        : ({ status, statusText: '', data, headers: {}, config } as AxiosResponse)
    return new AxiosError('Request failed', 'ERR', config, undefined, response)
  }

  it.each([
    [err(400, { detail: 'Bad slug' }), 'Bad slug'],
    [
      err(422, {
        detail: [
          { loc: ['body', 'email'], msg: 'invalid email', type: 'value_error' },
          { loc: ['body'], msg: 'bad body', type: 'value_error' },
        ],
      }),
      'email: invalid email; bad body',
    ],
    [err(429, { error: 'Rate limit exceeded: 10 per 1 minute' }), 'Too many requests. Please wait a moment and try again.'],
    [err(401), 'Your session has expired. Please log in again.'],
    [err(403), 'You do not have permission to do that.'],
    [err(404), 'The requested resource was not found.'],
    [err(503), 'Server error. Please try again later.'],
    [err(undefined), 'Network error. Check your connection and try again.'],
    [err(418), 'Request failed'],
    [new Error('plain'), 'plain'],
    ['text', 'text'],
    [42, 'Something went wrong. Please try again.'],
  ])('%#', (input, expected) => {
    expect(apiModule.getErrorMessage(input)).toBe(expected)
  })
})

describe('getErrorMessageAsync', () => {
  function blobErr(status: number, body: string, type = 'application/json'): AxiosError {
    const config = { headers: new AxiosHeaders() } as InternalAxiosRequestConfig
    const response = {
      status,
      statusText: '',
      data: new Blob([body], { type }),
      headers: {},
      config,
    } as AxiosResponse
    return new AxiosError('Request failed', 'ERR', config, undefined, response)
  }

  it('reads the JSON detail from a Blob error body', async () => {
    await expect(
      apiModule.getErrorMessageAsync(blobErr(400, JSON.stringify({ detail: 'Invalid date range' }))),
    ).resolves.toBe('Invalid date range')
  })

  it('falls back to the status message for a non-JSON Blob body', async () => {
    await expect(apiModule.getErrorMessageAsync(blobErr(503, 'upstream down', 'text/plain'))).resolves.toBe(
      'Server error. Please try again later.',
    )
  })

  it('delegates non-Blob errors to getErrorMessage', async () => {
    await expect(apiModule.getErrorMessageAsync(new Error('plain'))).resolves.toBe('plain')
  })
})
