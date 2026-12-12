import { format, formatDistanceToNow } from 'date-fns'
import { ArrowLeft, Calendar, Mail, MessageSquare, User } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'

import { EmptyState } from '@/components/common/EmptyState'
import { GlassCard } from '@/components/common/GlassCard'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { CategoryBadge } from '@/components/feedback/CategoryBadge'
import { DeleteFeedbackDialog } from '@/components/feedback/DeleteFeedbackDialog'
import { RatingStars } from '@/components/feedback/RatingStars'
import { StatusBadge } from '@/components/feedback/StatusBadge'
import { TagPicker } from '@/components/feedback/TagPicker'
import { ReadOnlyBanner } from '@/components/projects/ReadOnlyBanner'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { useFeedback, useUpdateFeedback } from '@/hooks/useFeedback'
import { useProjectAccess } from '@/hooks/useProjectAccess'
import { useProject } from '@/hooks/useProjects'
import { getErrorMessage } from '@/services/api'
import {
  FEEDBACK_CATEGORIES,
  FEEDBACK_CATEGORY_LABELS,
  FEEDBACK_STATUSES,
  FEEDBACK_STATUS_LABELS,
  type FeedbackCategory,
  type FeedbackStatus,
  type FeedbackUpdate,
} from '@/types'

function MetaRow({ icon, label, children }: { icon: ReactNode; label: string; children: ReactNode }) {
  return (
    <div className="flex items-start gap-3">
      <span className="mt-0.5 text-muted-foreground [&_svg]:size-4">{icon}</span>
      <div className="min-w-0">
        <dt className="text-xs text-muted-foreground">{label}</dt>
        <dd className="text-sm break-words">{children}</dd>
      </div>
    </div>
  )
}

export default function FeedbackDetailPage() {
  const params = useParams<{ id: string }>()
  const feedbackId = Number(params.id)
  const navigate = useNavigate()

  const feedbackQuery = useFeedback(feedbackId)
  const feedback = feedbackQuery.data
  const projectQuery = useProject(feedback?.project_id)
  const updateFeedback = useUpdateFeedback(feedbackId)
  const { isReadOnly } = useProjectAccess(projectQuery.data)

  const save = (data: FeedbackUpdate, successMessage: string) => {
    updateFeedback.mutate(data, {
      onSuccess: () => toast.success(successMessage),
      onError: (err) => toast.error(getErrorMessage(err)),
    })
  }

  if (!Number.isFinite(feedbackId) || feedbackId <= 0 || feedbackQuery.isError) {
    return (
      <PageWrapper title="Feedback">
        <EmptyState
          title="Feedback not found"
          description={
            feedbackQuery.isError
              ? getErrorMessage(feedbackQuery.error)
              : 'This feedback does not exist or you do not have access to it.'
          }
          action={
            <Button asChild variant="outline">
              <Link to="/projects">Back to projects</Link>
            </Button>
          }
        />
      </PageWrapper>
    )
  }

  if (!feedback) {
    return <LoadingSkeleton variant="page" />
  }

  const inboxPath = `/projects/${feedback.project_id}/feedback`
  const created = new Date(feedback.created_at)

  return (
    <PageWrapper>
      <div className="flex flex-col gap-4">
        <Button asChild variant="ghost" size="sm" className="w-fit">
          <Link to={inboxPath}>
            <ArrowLeft aria-hidden="true" />
            Back to {projectQuery.data?.name ?? 'inbox'}
          </Link>
        </Button>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2">
            <h1 className="text-2xl font-bold tracking-tight break-words sm:text-3xl">{feedback.title}</h1>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={feedback.status} />
              <CategoryBadge category={feedback.category} />
              <RatingStars rating={feedback.rating} />
            </div>
          </div>
          {!isReadOnly && (
            <DeleteFeedbackDialog
              feedbackId={feedback.id}
              feedbackTitle={feedback.title}
              onDeleted={() => navigate(inboxPath, { replace: true })}
            />
          )}
        </div>
      </div>

      {isReadOnly && projectQuery.data && <ReadOnlyBanner project={projectQuery.data} />}

      <div className="grid gap-6 lg:grid-cols-3">
        <GlassCard hoverable={false} className="lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-muted-foreground">Message</h2>
          {/* Plain text only: user-submitted content is never rendered as HTML. */}
          <p className="text-sm leading-relaxed break-words whitespace-pre-wrap">{feedback.message}</p>
        </GlassCard>

        <div className="flex flex-col gap-6">
          <GlassCard hoverable={false} className="space-y-4">
            <h2 className="text-sm font-semibold text-muted-foreground">Triage</h2>
            <div className="space-y-1.5">
              <Label htmlFor="feedback-status">Status</Label>
              <Select
                value={feedback.status}
                disabled={isReadOnly}
                onValueChange={(v) =>
                  save({ status: v as FeedbackStatus }, `Status set to ${FEEDBACK_STATUS_LABELS[v as FeedbackStatus]}`)
                }
              >
                <SelectTrigger id="feedback-status" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {FEEDBACK_STATUSES.map((s) => (
                    <SelectItem key={s} value={s}>
                      {FEEDBACK_STATUS_LABELS[s]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="feedback-category">Category</Label>
              <Select
                value={feedback.category}
                disabled={isReadOnly}
                onValueChange={(v) =>
                  save(
                    { category: v as FeedbackCategory },
                    `Category set to ${FEEDBACK_CATEGORY_LABELS[v as FeedbackCategory]}`,
                  )
                }
              >
                <SelectTrigger id="feedback-category" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {FEEDBACK_CATEGORIES.map((c) => (
                    <SelectItem key={c} value={c}>
                      {FEEDBACK_CATEGORY_LABELS[c]}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1.5">
              <span className="text-sm leading-none font-medium">Tags</span>
              <TagPicker
                projectId={feedback.project_id}
                value={feedback.tags.map((t) => t.id)}
                onChange={(tagIds) => save({ tag_ids: tagIds }, 'Tags updated')}
                disabled={isReadOnly || updateFeedback.isPending}
              />
            </div>
          </GlassCard>

          <GlassCard hoverable={false}>
            <h2 className="mb-4 text-sm font-semibold text-muted-foreground">Details</h2>
            <dl className="space-y-4">
              <MetaRow icon={<User aria-hidden="true" />} label="Submitted by">
                {feedback.submitter_name ?? <span className="text-muted-foreground">Anonymous</span>}
              </MetaRow>
              <MetaRow icon={<Mail aria-hidden="true" />} label="Email">
                {feedback.submitter_email ? (
                  <a href={`mailto:${feedback.submitter_email}`} className="text-primary hover:underline">
                    {feedback.submitter_email}
                  </a>
                ) : (
                  <span className="text-muted-foreground">Not provided</span>
                )}
              </MetaRow>
              <MetaRow icon={<MessageSquare aria-hidden="true" />} label="Source">
                {feedback.source === 'form' ? 'Public form' : 'Added manually'}
              </MetaRow>
              <MetaRow icon={<Calendar aria-hidden="true" />} label="Received">
                <time dateTime={feedback.created_at}>
                  {format(created, 'PPP p')}{' '}
                  <span className="text-muted-foreground">
                    ({formatDistanceToNow(created, { addSuffix: true })})
                  </span>
                </time>
              </MetaRow>
            </dl>
          </GlassCard>
        </div>
      </div>
    </PageWrapper>
  )
}
