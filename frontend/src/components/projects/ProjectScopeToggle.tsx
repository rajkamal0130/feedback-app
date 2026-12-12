import { ScopeToggle } from '@/components/projects/ScopeToggle'
import { useProjectScope } from '@/hooks/useProjectScope'

/** ScopeToggle bound to the `?scope=` URL param. Renders nothing for non-admins. */
export function ProjectScopeToggle({ className }: { className?: string }) {
  const { scope, canSwitch, setScope } = useProjectScope()
  if (!canSwitch) return null
  return <ScopeToggle value={scope} onChange={setScope} className={className} />
}

export default ProjectScopeToggle
