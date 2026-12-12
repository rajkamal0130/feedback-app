import {
  keepPreviousData,
  useMutation,
  useQuery,
  useQueryClient,
  type QueryClient,
} from '@tanstack/react-query'

import { feedbackService, tagService } from '@/services/feedbackService'
import type { Feedback, FeedbackCreate, FeedbackFilters, FeedbackUpdate, TagCreate } from '@/types'

export const feedbackKeys = {
  all: ['feedback'] as const,
  list: (projectId: number, filters: FeedbackFilters) => ['feedback', projectId, filters] as const,
  detail: (id: number) => ['feedback', 'detail', id] as const,
}

export const tagKeys = {
  list: (projectId: number) => ['tags', projectId] as const,
}

/**
 * Feedback mutations change list contents, analytics aggregates and each
 * project's `feedback_count`, so all three key families are refreshed.
 */
function invalidateFeedbackAndAnalytics(queryClient: QueryClient): Promise<unknown> {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: ['feedback'] }),
    queryClient.invalidateQueries({ queryKey: ['analytics'] }),
    queryClient.invalidateQueries({ queryKey: ['projects'] }),
  ])
}

/** Paginated, filtered feedback list. Keeps the previous page visible while fetching. */
export function useFeedbackList(projectId: number, filters: FeedbackFilters) {
  return useQuery({
    queryKey: feedbackKeys.list(projectId, filters),
    queryFn: () => feedbackService.list(projectId, filters),
    placeholderData: keepPreviousData,
    enabled: Number.isFinite(projectId) && projectId > 0,
  })
}

export function useFeedback(id: number) {
  return useQuery({
    queryKey: feedbackKeys.detail(id),
    queryFn: () => feedbackService.get(id),
    enabled: Number.isFinite(id) && id > 0,
  })
}

interface UpdateContext {
  previous: Feedback | undefined
}

/** Update status/category/tags. Optimistically patches status & category on the detail query. */
export function useUpdateFeedback(id: number) {
  const queryClient = useQueryClient()
  return useMutation<Feedback, Error, FeedbackUpdate, UpdateContext>({
    mutationFn: (data) => feedbackService.update(id, data),
    onMutate: async (data) => {
      const key = feedbackKeys.detail(id)
      await queryClient.cancelQueries({ queryKey: key })
      const previous = queryClient.getQueryData<Feedback>(key)
      if (previous) {
        queryClient.setQueryData<Feedback>(key, {
          ...previous,
          ...(data.status !== undefined ? { status: data.status } : {}),
          ...(data.category !== undefined ? { category: data.category } : {}),
        })
      }
      return { previous }
    },
    onError: (_err, _data, context) => {
      if (context?.previous) {
        queryClient.setQueryData(feedbackKeys.detail(id), context.previous)
      }
    },
    onSuccess: (updated) => {
      queryClient.setQueryData(feedbackKeys.detail(id), updated)
    },
    onSettled: () => invalidateFeedbackAndAnalytics(queryClient),
  })
}

export function useDeleteFeedback() {
  const queryClient = useQueryClient()
  return useMutation<void, Error, number>({
    mutationFn: (id) => feedbackService.remove(id),
    onSuccess: (_data, id) => {
      queryClient.removeQueries({ queryKey: feedbackKeys.detail(id) })
    },
    onSettled: () => invalidateFeedbackAndAnalytics(queryClient),
  })
}

export function useCreateFeedback(projectId: number) {
  const queryClient = useQueryClient()
  return useMutation<Feedback, Error, FeedbackCreate>({
    mutationFn: (data) => feedbackService.create(projectId, data),
    onSettled: () => invalidateFeedbackAndAnalytics(queryClient),
  })
}

export function useTags(projectId: number) {
  return useQuery({
    queryKey: tagKeys.list(projectId),
    queryFn: () => tagService.list(projectId),
    enabled: Number.isFinite(projectId) && projectId > 0,
  })
}

export function useCreateTag(projectId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (data: TagCreate) => tagService.create(projectId, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: tagKeys.list(projectId) }),
  })
}

export function useDeleteTag(projectId: number) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (tagId: number) => tagService.remove(tagId),
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: tagKeys.list(projectId) }),
        queryClient.invalidateQueries({ queryKey: ['feedback'] }),
        queryClient.invalidateQueries({ queryKey: ['analytics'] }),
      ]),
  })
}
