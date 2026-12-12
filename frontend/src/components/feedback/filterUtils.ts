import {
  FEEDBACK_CATEGORIES,
  FEEDBACK_STATUSES,
  type FeedbackCategory,
  type FeedbackFilters,
  type FeedbackStatus,
} from '@/types'

export const DEFAULT_PAGE_SIZE = 20

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/

/** True when any filter (other than pagination) is active. */
export function hasActiveFilters(filters: FeedbackFilters): boolean {
  return Boolean(
    filters.status ||
      filters.category ||
      filters.rating ||
      filters.tag_id ||
      filters.from ||
      filters.to ||
      filters.q,
  )
}

function positiveInt(raw: string | null): number | undefined {
  if (raw === null) return undefined
  const n = Number(raw)
  return Number.isInteger(n) && n > 0 ? n : undefined
}

/** Parse (and sanitize) inbox filters from URL search params. */
export function filtersFromSearchParams(params: URLSearchParams): FeedbackFilters {
  const status = params.get('status')
  const category = params.get('category')
  const rating = positiveInt(params.get('rating'))
  const from = params.get('from')
  const to = params.get('to')
  const q = params.get('q')?.trim()
  return {
    status: FEEDBACK_STATUSES.includes(status as FeedbackStatus) ? (status as FeedbackStatus) : undefined,
    category: FEEDBACK_CATEGORIES.includes(category as FeedbackCategory)
      ? (category as FeedbackCategory)
      : undefined,
    rating: rating !== undefined && rating <= 5 ? rating : undefined,
    tag_id: positiveInt(params.get('tag_id')),
    from: from && DATE_RE.test(from) ? from : undefined,
    to: to && DATE_RE.test(to) ? to : undefined,
    q: q ? q : undefined,
    page: positiveInt(params.get('page')) ?? 1,
    page_size: DEFAULT_PAGE_SIZE,
  }
}

/** Serialize filters to URL search params (omits empty values, page 1 and page_size). */
export function filtersToSearchParams(filters: FeedbackFilters): URLSearchParams {
  const params = new URLSearchParams()
  if (filters.status) params.set('status', filters.status)
  if (filters.category) params.set('category', filters.category)
  if (filters.rating) params.set('rating', String(filters.rating))
  if (filters.tag_id) params.set('tag_id', String(filters.tag_id))
  if (filters.from) params.set('from', filters.from)
  if (filters.to) params.set('to', filters.to)
  if (filters.q) params.set('q', filters.q)
  if (filters.page && filters.page > 1) params.set('page', String(filters.page))
  return params
}

/** Filters without pagination (used for CSV export). */
export function withoutPagination(filters: FeedbackFilters): FeedbackFilters {
  const { page: _page, page_size: _pageSize, ...rest } = filters
  return rest
}
