import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import type { ProjectScope } from '@/types'

export interface ScopeToggleProps {
  value: ProjectScope
  onChange: (scope: ProjectScope) => void
  className?: string
}

const OPTIONS: readonly { value: ProjectScope; label: string }[] = [
  { value: 'mine', label: 'My projects' },
  { value: 'all', label: 'All projects' },
]

/** Segmented "My projects" / "All projects" switch shown to admins. */
export function ScopeToggle({ value, onChange, className }: ScopeToggleProps) {
  return (
    <Tabs
      value={value}
      onValueChange={(v) => {
        if (v === 'mine' || v === 'all') onChange(v)
      }}
      className={className}
    >
      <TabsList aria-label="Project scope">
        {OPTIONS.map((o) => (
          <TabsTrigger key={o.value} value={o.value}>
            {o.label}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  )
}

export default ScopeToggle
