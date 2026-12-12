import { formatDistanceToNow, parseISO } from 'date-fns'
import { BarChart3, FolderKanban, Inbox, MessageSquare, Plus, Sparkles, Star } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'

import { formatCount } from '@/components/charts/chartUtils'
import { EmptyState } from '@/components/common/EmptyState'
import { GlassCard } from '@/components/common/GlassCard'
import { GradientButton } from '@/components/common/GradientButton'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { StatTile } from '@/components/common/StatTile'
import { CategoryBadge } from '@/components/feedback/CategoryBadge'
import { StatusBadge } from '@/components/feedback/StatusBadge'
import { ProjectScopeToggle } from '@/components/projects/ProjectScopeToggle'
import { Button } from '@/components/ui/button'
import { useDashboardOverview } from '@/hooks/useAnalytics'
import { useAuth } from '@/hooks/useAuth'
import { useProjectScope } from '@/hooks/useProjectScope'
import { useProjects } from '@/hooks/useProjects'
import { getErrorMessage } from '@/services/api'
import type { Feedback, Project } from '@/types'

function greeting(now: Date = new Date()): string {
  const h = now.getHours()
  if (h < 12) return 'Good morning'
  if (h < 18) return 'Good afternoon'
  return 'Good evening'
}

function relativeTime(iso: string): string {
  const d = parseISO(iso)
  return Number.isNaN(d.getTime()) ? '' : formatDistanceToNow(d, { addSuffix: true })
}

function RecentFeedbackList({ items, projects }: { items: Feedback[]; projects: Map<number, Project> }) {
  if (items.length === 0) {
    return (
      <EmptyState
        title="No feedback yet"
        description="Share your project's public form link to start collecting feedback."
        icon={<Inbox aria-hidden="true" />}
      />
    )
  }
  return (
    <ul className="divide-y">
      {items.map((f) => {
        const project = projects.get(f.project_id)
        return (
          <li key={f.id} className="relative flex flex-col gap-2 py-3 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0 space-y-1">
              <Link
                to={`/feedback/${f.id}`}
                className="block truncate font-medium after:absolute after:inset-0 after:content-[''] hover:underline focus-visible:outline-none focus-visible:after:rounded-lg focus-visible:after:ring-2 focus-visible:after:ring-ring"
              >
                {f.title}
              </Link>
              <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground">
                <Link to={`/projects/${f.project_id}/feedback`} className="relative z-10 hover:text-foreground hover:underline">
                  {project?.name ?? `Project #${f.project_id}`}
                </Link>
                <span aria-hidden="true">·</span>
                <time dateTime={f.created_at}>{relativeTime(f.created_at)}</time>
              </div>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <CategoryBadge category={f.category} />
              <StatusBadge status={f.status} />
            </div>
          </li>
        )
      })}
    </ul>
  )
}

function ProjectQuickLinks({ projects, showOwner }: { projects: Project[]; showOwner: boolean }) {
  return (
    <ul className="space-y-2">
      {projects.map((p) => (
        <li key={p.id} className="flex items-center justify-between gap-2 rounded-xl border px-3 py-2">
          <div className="min-w-0">
            <Link to={`/projects/${p.id}/feedback`} className="block truncate text-sm font-medium hover:underline">
              {p.name}
            </Link>
            <span className="block truncate text-xs text-muted-foreground">
              {formatCount(p.feedback_count)} feedback
              {showOwner ? ` · ${p.owner_name}` : ''}
            </span>
          </div>
          <Button asChild variant="ghost" size="sm" aria-label={`${p.name} analytics`}>
            <Link to={`/projects/${p.id}/analytics`}>
              <BarChart3 aria-hidden="true" />
              Analytics
            </Link>
          </Button>
        </li>
      ))}
    </ul>
  )
}

export default function DashboardPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const { scope, canSwitch } = useProjectScope()
  const isAll = scope === 'all'
  const overview = useDashboardOverview(scope)
  const projects = useProjects(scope)

  const firstName = user?.full_name?.trim().split(/\s+/)[0] ?? ''
  const title = firstName ? `${greeting()}, ${firstName}` : greeting()
  const projectList = projects.data ?? []
  const projectMap = new Map(projectList.map((p) => [p.id, p]))
  const o = overview.data

  const newProjectButton = (
    <GradientButton onClick={() => navigate('/projects/new')}>
      <Plus className="size-4" aria-hidden="true" />
      New project
    </GradientButton>
  )

  if (isAll && projects.isSuccess && projectList.length === 0) {
    return (
      <PageWrapper title={title} description="Welcome to FeedbackHub." actions={<ProjectScopeToggle />}>
        <EmptyState
          title="No projects on the platform yet"
          description="Once users create projects, their feedback and stats will appear here."
          icon={<FolderKanban aria-hidden="true" />}
        />
      </PageWrapper>
    )
  }

  if (projects.isSuccess && projectList.length === 0) {
    return (
      <PageWrapper title={title} description="Welcome to FeedbackHub." actions={<ProjectScopeToggle />}>
        <EmptyState
          title="Create your first project"
          description="Projects give you a public feedback form, an inbox to triage it, and analytics to learn from it."
          icon={<FolderKanban aria-hidden="true" />}
          action={
            <GradientButton onClick={() => navigate('/projects/new')}>
              <Plus className="size-4" aria-hidden="true" />
              Create your first project
            </GradientButton>
          }
        />
      </PageWrapper>
    )
  }

  return (
    <PageWrapper
      title={title}
      description={
        isAll ? "Here's what's happening across all projects on the platform." : "Here's what's happening across your projects."
      }
      actions={
        <>
          <ProjectScopeToggle />
          {newProjectButton}
        </>
      }
    >
      {overview.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getErrorMessage(overview.error)}
        </p>
      )}

      {overview.isPending ? (
        <LoadingSkeleton variant="stats" count={4} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <StatTile label="Projects" value={formatCount(o?.total_projects ?? 0)} icon={<FolderKanban />} />
          <StatTile label="Total feedback" value={formatCount(o?.total_feedback ?? 0)} icon={<MessageSquare />} />
          <StatTile label="New (30 days)" value={formatCount(o?.new_feedback ?? 0)} icon={<Sparkles />} />
          <StatTile
            label="Avg rating"
            value={o?.avg_rating != null ? o.avg_rating.toFixed(1) : '—'}
            icon={<Star />}
          />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <GlassCard hoverable={false} className="lg:col-span-2">
          <section aria-labelledby="recent-feedback-heading" className="space-y-4">
            <h2 id="recent-feedback-heading" className="text-base font-semibold">
              Recent feedback
            </h2>
            {overview.isPending ? (
              <LoadingSkeleton variant="list" count={5} />
            ) : (
              <RecentFeedbackList items={o?.recent_feedback ?? []} projects={projectMap} />
            )}
          </section>
        </GlassCard>

        <GlassCard hoverable={false}>
          <section aria-labelledby="projects-heading" className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 id="projects-heading" className="text-base font-semibold">
                {isAll ? 'All projects' : 'Your projects'}
              </h2>
              <Link to={canSwitch ? `/projects?scope=${scope}` : '/projects'} className="text-sm text-muted-foreground hover:text-foreground hover:underline">
                View all
              </Link>
            </div>
            {projects.isPending ? (
              <LoadingSkeleton variant="list" count={3} />
            ) : projects.isError ? (
              <p role="alert" className="text-sm text-destructive">
                {getErrorMessage(projects.error)}
              </p>
            ) : (
              <ProjectQuickLinks projects={projectList} showOwner={isAll} />
            )}
          </section>
        </GlassCard>
      </div>
    </PageWrapper>
  )
}
