import api from '@/services/api'
import type {
  Feedback,
  FeedbackCreate,
  FeedbackFilters,
  FeedbackUpdate,
  MessageResponse,
  Page,
  Tag,
  TagCreate,
} from '@/types'

export const feedbackService = {
  list: async (projectId: number, filters: FeedbackFilters = {}): Promise<Page<Feedback>> =>
    (await api.get<Page<Feedback>>(`/projects/${projectId}/feedback`, { params: filters })).data,
  create: async (projectId: number, data: FeedbackCreate): Promise<Feedback> =>
    (await api.post<Feedback>(`/projects/${projectId}/feedback`, data)).data,
  /** Public form submission. The API returns only a confirmation message (201). */
  submitPublic: async (slug: string, data: FeedbackCreate): Promise<MessageResponse> =>
    (await api.post<MessageResponse>(`/public/${slug}/feedback`, data)).data,
  get: async (id: number): Promise<Feedback> => (await api.get<Feedback>(`/feedback/${id}`)).data,
  update: async (id: number, data: FeedbackUpdate): Promise<Feedback> =>
    (await api.put<Feedback>(`/feedback/${id}`, data)).data,
  remove: async (id: number): Promise<void> => {
    await api.delete(`/feedback/${id}`)
  },
}

export const tagService = {
  list: async (projectId: number): Promise<Tag[]> =>
    (await api.get<Tag[]>(`/projects/${projectId}/tags`)).data,
  create: async (projectId: number, data: TagCreate): Promise<Tag> =>
    (await api.post<Tag>(`/projects/${projectId}/tags`, data)).data,
  remove: async (id: number): Promise<void> => {
    await api.delete(`/tags/${id}`)
  },
}
