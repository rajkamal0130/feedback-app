/**
 * FeedbackHub shared types.
 *
 * These mirror the backend Pydantic response schemas. Field names are
 * snake_case to match the JSON returned by the API. Datetimes are ISO-8601
 * strings; dates (TrendPoint.date) are "YYYY-MM-DD" strings.
 */

// ---------------------------------------------------------------------------
// Enums (string unions)
// ---------------------------------------------------------------------------

export type FeedbackStatus =
  | 'new'
  | 'under_review'
  | 'planned'
  | 'in_progress'
  | 'done'
  | 'closed'

export type FeedbackCategory = 'bug' | 'feature_request' | 'improvement' | 'praise' | 'other'

export type FeedbackSource = 'form' | 'manual'

export const FEEDBACK_STATUSES: readonly FeedbackStatus[] = [
  'new',
  'under_review',
  'planned',
  'in_progress',
  'done',
  'closed',
] as const

export const FEEDBACK_CATEGORIES: readonly FeedbackCategory[] = [
  'bug',
  'feature_request',
  'improvement',
  'praise',
  'other',
] as const

export const FEEDBACK_SOURCES: readonly FeedbackSource[] = ['form', 'manual'] as const

export const FEEDBACK_STATUS_LABELS: Record<FeedbackStatus, string> = {
  new: 'New',
  under_review: 'Under review',
  planned: 'Planned',
  in_progress: 'In progress',
  done: 'Done',
  closed: 'Closed',
}

export const FEEDBACK_CATEGORY_LABELS: Record<FeedbackCategory, string> = {
  bug: 'Bug',
  feature_request: 'Feature request',
  improvement: 'Improvement',
  praise: 'Praise',
  other: 'Other',
}

// ---------------------------------------------------------------------------
// Generic API shapes
// ---------------------------------------------------------------------------

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}

export interface PaginationParams {
  page?: number
  page_size?: number
}

export interface MessageResponse {
  message: string
}

/** FastAPI error body: `{detail: string}` or validation `{detail: ValidationErrorItem[]}`. */
export interface ValidationErrorItem {
  loc: (string | number)[]
  msg: string
  type: string
}

export interface ApiErrorBody {
  detail?: string | ValidationErrorItem[]
}

// ---------------------------------------------------------------------------
// Auth / Users
// ---------------------------------------------------------------------------

export interface User {
  id: number
  email: string
  full_name: string
  is_active: boolean
  is_verified: boolean
  is_admin: boolean
  created_at: string
  updated_at: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
}

export interface LoginRequest {
  email: string
  password: string
}

export interface RegisterRequest {
  email: string
  password: string
  full_name: string
}

export interface RefreshRequest {
  refresh_token: string
}

export interface UpdateProfileRequest {
  full_name: string
}

export interface ChangePasswordRequest {
  current_password: string
  new_password: string
}

// ---------------------------------------------------------------------------
// Projects
// ---------------------------------------------------------------------------

/** Which projects a list/overview covers: the caller's own, or every user's (admins only). */
export type ProjectScope = 'mine' | 'all'

export const PROJECT_SCOPES: readonly ProjectScope[] = ['mine', 'all'] as const

export interface Project {
  id: number
  user_id: number
  /** Full name of the owning user. */
  owner_name: string
  /** Email of the owning user. */
  owner_email: string
  name: string
  slug: string
  description: string | null
  is_active: boolean
  feedback_count: number
  created_at: string
  updated_at: string
}

export interface ProjectCreate {
  name: string
  description?: string | null
  slug?: string
}

export interface ProjectUpdate {
  name?: string
  description?: string | null
  slug?: string
  is_active?: boolean
}

/** Response of GET /public/{slug}. */
export interface PublicProject {
  name: string
  slug: string
  description: string | null
}

// ---------------------------------------------------------------------------
// Tags
// ---------------------------------------------------------------------------

export interface Tag {
  id: number
  project_id: number
  name: string
  color: string
  created_at: string
  updated_at: string
}

export interface TagCreate {
  name: string
  color: string
}

// ---------------------------------------------------------------------------
// Feedback
// ---------------------------------------------------------------------------

export interface Feedback {
  id: number
  project_id: number
  title: string
  message: string
  category: FeedbackCategory
  rating: number | null
  status: FeedbackStatus
  submitter_name: string | null
  submitter_email: string | null
  source: FeedbackSource
  tags: Tag[]
  created_at: string
  updated_at: string
}

/** Body for POST /public/{slug}/feedback and POST /projects/{id}/feedback. */
export interface FeedbackCreate {
  title: string
  message: string
  category?: FeedbackCategory
  rating?: number | null
  submitter_name?: string | null
  submitter_email?: string | null
}

export interface FeedbackUpdate {
  status?: FeedbackStatus
  category?: FeedbackCategory
  tag_ids?: number[]
}

export interface FeedbackFilters extends PaginationParams {
  status?: FeedbackStatus
  category?: FeedbackCategory
  rating?: number
  tag_id?: number
  from?: string
  to?: string
  q?: string
}

// ---------------------------------------------------------------------------
// Analytics
// ---------------------------------------------------------------------------

export interface ChartPoint {
  label: string
  value: number
}

export interface TrendPoint {
  date: string
  count: number
}

export type TrendInterval = 'day' | 'week' | 'month'

export type BreakdownBy = 'category' | 'status' | 'rating'

export interface DateRangeParams {
  from?: string
  to?: string
}

export interface AnalyticsSummary {
  total: number
  new_in_period: number
  avg_rating: number | null
  resolved_pct: number
  /** Percent change vs previous period of equal length (null when no prior data). */
  new_in_period_change: number | null
  avg_rating_change: number | null
  resolved_pct_change: number | null
}

export interface DashboardOverview {
  total_projects: number
  total_feedback: number
  new_feedback: number
  avg_rating: number | null
  recent_feedback: Feedback[]
}

// ---------------------------------------------------------------------------
// Admin
// ---------------------------------------------------------------------------

export interface AdminStats {
  total_users: number
  total_projects: number
  total_feedback: number
  signups_per_day: TrendPoint[]
}

export interface AdminUserUpdate {
  is_active?: boolean
  is_admin?: boolean
}

export interface AdminUsersParams extends PaginationParams {
  q?: string
}
