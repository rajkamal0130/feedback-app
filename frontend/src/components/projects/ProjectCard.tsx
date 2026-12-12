import { BarChart3, Eye, Inbox, MessageSquare, Settings, UserRound } from 'lucide-react'
import { Link } from 'react-router-dom'

import { GlassCard } from '@/components/common/GlassCard'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useProjectAccess } from '@/hooks/useProjectAccess'
import type { Project } from '@/types'

export interface ProjectCardProps {
  project: Project
  /** Show the owner's name (used in the admin "All projects" view). */
  showOwner?: boolean
}

export function ProjectCard({ project, showOwner = false }: ProjectCardProps) {
  const count = project.feedback_count
  const { isReadOnly } = useProjectAccess(project)
  return (
    <GlassCard className="flex h-full flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1">
          <Link
            to={`/projects/${project.id}/feedback`}
            className="block truncate text-lg font-semibold hover:text-violet-700 dark:hover:text-violet-300"
          >
            {project.name}
          </Link>
          <p className="truncate font-mono text-xs text-muted-foreground">/f/{project.slug}</p>
        </div>
        <div className="flex shrink-0 flex-wrap justify-end gap-1">
          {isReadOnly && (
            <Badge variant="outline" className="text-muted-foreground">
              <Eye aria-hidden="true" /> Read-only
            </Badge>
          )}
          {project.is_active ? (
            <Badge className="bg-emerald-500/15 text-emerald-700 dark:text-emerald-400">Active</Badge>
          ) : (
            <Badge variant="secondary">Inactive</Badge>
          )}
        </div>
      </div>
      {showOwner && (
        <p className="flex min-w-0 items-center gap-1.5 text-xs text-muted-foreground" title={project.owner_email}>
          <UserRound className="size-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">Owner: {project.owner_name}</span>
        </p>
      )}
      <p className="line-clamp-2 min-h-10 text-sm text-muted-foreground">
        {project.description || 'No description'}
      </p>
      <div className="flex items-center gap-2 text-sm">
        <MessageSquare className="size-4 text-violet-600" aria-hidden="true" />
        <span className="font-semibold tabular-nums">{count}</span>
        <span className="text-muted-foreground">{count === 1 ? 'feedback item' : 'feedback items'}</span>
      </div>
      <div className="mt-auto flex flex-wrap gap-2 border-t pt-4">
        <Button variant="outline" size="sm" asChild>
          <Link to={`/projects/${project.id}/feedback`}>
            <Inbox aria-hidden="true" /> Feedback
          </Link>
        </Button>
        <Button variant="outline" size="sm" asChild>
          <Link to={`/projects/${project.id}/analytics`}>
            <BarChart3 aria-hidden="true" /> Analytics
          </Link>
        </Button>
        {!isReadOnly && (
          <Button variant="ghost" size="sm" asChild>
            <Link to={`/projects/${project.id}/settings`} aria-label={`Settings for ${project.name}`}>
              <Settings aria-hidden="true" /> Settings
            </Link>
          </Button>
        )}
      </div>
    </GlassCard>
  )
}

export default ProjectCard
