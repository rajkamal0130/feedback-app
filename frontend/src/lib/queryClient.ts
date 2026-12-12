import { QueryClient } from '@tanstack/react-query'
import { isAxiosError } from 'axios'

/** Shared TanStack Query client. */
export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      retry: (failureCount, error) => {
        // Do not retry client errors (auth, not found, validation...).
        if (isAxiosError(error)) {
          const status = error.response?.status
          if (status !== undefined && status >= 400 && status < 500) return false
        }
        return failureCount < 2
      },
    },
    mutations: {
      retry: false,
    },
  },
})
