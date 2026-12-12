import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError, AxiosHeaders, type AxiosResponse } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { LoginForm } from '@/components/auth/LoginForm'
import type { AuthContextValue } from '@/context/AuthContext'
import { useAuth } from '@/hooks/useAuth'
import type { ApiErrorBody } from '@/types'

import { makeAuth, testUser } from './testUtils'

vi.mock('@/hooks/useAuth', () => ({ useAuth: vi.fn() }))

const mockedUseAuth = vi.mocked(useAuth)

function apiError(status: number, detail: string): AxiosError<ApiErrorBody> {
  const headers = new AxiosHeaders()
  const response: AxiosResponse<ApiErrorBody> = {
    data: { detail },
    status,
    statusText: '',
    headers,
    config: { headers },
  }
  return new AxiosError('Request failed', 'ERR_BAD_REQUEST', { headers }, null, response)
}

describe('LoginForm', () => {
  let auth: AuthContextValue

  beforeEach(() => {
    auth = makeAuth()
    mockedUseAuth.mockReturnValue(auth)
  })

  it('shows validation errors and does not call login when empty', async () => {
    const user = userEvent.setup()
    render(<LoginForm />)

    await user.click(screen.getByRole('button', { name: /log in/i }))

    expect(await screen.findByText('Email is required')).toBeInTheDocument()
    expect(screen.getByText('Password is required')).toBeInTheDocument()
    expect(auth.login).not.toHaveBeenCalled()
  })

  it('rejects an invalid email address', async () => {
    const user = userEvent.setup()
    render(<LoginForm />)

    await user.type(screen.getByLabelText('Email'), 'not-an-email')
    await user.type(screen.getByLabelText('Password'), 'secret123')
    await user.click(screen.getByRole('button', { name: /log in/i }))

    expect(await screen.findByText('Enter a valid email address')).toBeInTheDocument()
    expect(auth.login).not.toHaveBeenCalled()
  })

  it('calls login with the credentials and reports success', async () => {
    const user = userEvent.setup()
    const onSuccess = vi.fn()
    render(<LoginForm onSuccess={onSuccess} />)

    await user.type(screen.getByLabelText('Email'), 'ada@example.com')
    await user.type(screen.getByLabelText('Password'), 'secret123')
    await user.click(screen.getByRole('button', { name: /log in/i }))

    await waitFor(() => expect(auth.login).toHaveBeenCalledWith('ada@example.com', 'secret123'))
    await waitFor(() => expect(onSuccess).toHaveBeenCalledWith(testUser))
  })

  it('shows the server error message when login fails', async () => {
    auth = makeAuth({
      login: vi.fn<AuthContextValue['login']>().mockRejectedValue(apiError(401, 'Incorrect email or password')),
    })
    mockedUseAuth.mockReturnValue(auth)
    const user = userEvent.setup()
    render(<LoginForm />)

    await user.type(screen.getByLabelText('Email'), 'ada@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong-password')
    await user.click(screen.getByRole('button', { name: /log in/i }))

    expect(await screen.findByText('Incorrect email or password')).toBeInTheDocument()
  })
})
