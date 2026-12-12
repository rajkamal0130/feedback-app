import { ArrowLeft } from 'lucide-react'
import { Link, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'

import { GlassCard } from '@/components/common/GlassCard'
import { PageWrapper } from '@/components/common/PageWrapper'
import { ProjectForm } from '@/components/projects/ProjectForm'
import { Button } from '@/components/ui/button'
import { useCreateProject } from '@/hooks/useProjects'
import type { ProjectCreate } from '@/types'

export default function NewProjectPage() {
  const navigate = useNavigate()
  const createProject = useCreateProject()

  const handleSubmit = async (data: ProjectCreate) => {
    const project = await createProject.mutateAsync(data)
    toast.success(`Project "${project.name}" created`)
    navigate(`/projects/${project.id}/feedback`)
  }

  return (
    <PageWrapper
      title="New project"
      description="Each project gets its own public feedback form and analytics."
      actions={
        <Button variant="ghost" asChild>
          <Link to="/projects">
            <ArrowLeft aria-hidden="true" /> Back to projects
          </Link>
        </Button>
      }
    >
      <GlassCard hoverable={false} className="max-w-2xl">
        <ProjectForm
          onSubmit={handleSubmit}
          secondaryAction={
            <Button variant="ghost" type="button" onClick={() => navigate('/projects')}>
              Cancel
            </Button>
          }
        />
      </GlassCard>
    </PageWrapper>
  )
}
