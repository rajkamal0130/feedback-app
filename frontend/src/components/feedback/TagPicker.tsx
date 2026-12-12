import { Check, Plus, Tags } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { toast } from 'sonner'

import { TagChip } from '@/components/feedback/TagChip'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useCreateTag, useTags } from '@/hooks/useFeedback'
import { cn } from '@/lib/utils'
import { getErrorMessage } from '@/services/api'

const TAG_COLORS = [
  '#6366f1',
  '#8b5cf6',
  '#ec4899',
  '#ef4444',
  '#f59e0b',
  '#10b981',
  '#0ea5e9',
  '#64748b',
] as const

export interface TagPickerProps {
  projectId: number
  /** Selected tag ids. */
  value: number[]
  onChange: (tagIds: number[]) => void
  disabled?: boolean
  className?: string
}

/** Multi-select of project tags with inline "create tag" (name + color). */
export function TagPicker({ projectId, value, onChange, disabled = false, className }: TagPickerProps) {
  const { data: tags = [], isLoading } = useTags(projectId)
  const createTag = useCreateTag(projectId)
  const [open, setOpen] = useState(false)
  const [name, setName] = useState('')
  const [color, setColor] = useState<string>(TAG_COLORS[0])

  const selected = new Set(value)
  const selectedTags = tags.filter((t) => selected.has(t.id))

  const toggle = (id: number) => {
    onChange(selected.has(id) ? value.filter((v) => v !== id) : [...value, id])
  }

  const handleCreate = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    event.stopPropagation()
    const trimmed = name.trim()
    if (!trimmed) return
    if (tags.some((t) => t.name.toLowerCase() === trimmed.toLowerCase())) {
      toast.error(`A tag named "${trimmed}" already exists`)
      return
    }
    createTag.mutate(
      { name: trimmed, color },
      {
        onSuccess: (tag) => {
          setName('')
          toast.success(`Tag "${tag.name}" created`)
          onChange([...value, tag.id])
        },
        onError: (err) => toast.error(getErrorMessage(err)),
      },
    )
  }

  return (
    <div className={cn('flex flex-wrap items-center gap-2', className)}>
      {selectedTags.map((tag) => (
        <TagChip key={tag.id} tag={tag} />
      ))}
      {selectedTags.length === 0 && <span className="text-sm text-muted-foreground">No tags</span>}

      <Popover open={open} onOpenChange={setOpen}>
        <PopoverTrigger asChild>
          <Button variant="outline" size="sm" disabled={disabled}>
            <Tags aria-hidden="true" />
            Edit tags
          </Button>
        </PopoverTrigger>
        <PopoverContent align="start" className="w-72 p-0">
          <div className="max-h-60 overflow-y-auto p-1" role="listbox" aria-label="Tags" aria-multiselectable="true">
            {isLoading && <p className="p-2 text-sm text-muted-foreground">Loading tags…</p>}
            {!isLoading && tags.length === 0 && (
              <p className="p-2 text-sm text-muted-foreground">No tags yet. Create one below.</p>
            )}
            {tags.map((tag) => {
              const isSelected = selected.has(tag.id)
              return (
                <button
                  key={tag.id}
                  type="button"
                  role="option"
                  aria-selected={isSelected}
                  onClick={() => toggle(tag.id)}
                  disabled={disabled}
                  className="flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-sm hover:bg-accent focus-visible:bg-accent focus-visible:outline-none"
                >
                  <span
                    className={cn(
                      'flex size-4 items-center justify-center rounded border',
                      isSelected && 'border-primary bg-primary text-primary-foreground',
                    )}
                  >
                    {isSelected && <Check className="size-3" aria-hidden="true" />}
                  </span>
                  <span aria-hidden="true" className="size-2.5 rounded-full" style={{ backgroundColor: tag.color }} />
                  <span className="truncate">{tag.name}</span>
                </button>
              )
            })}
          </div>

          <form onSubmit={handleCreate} className="space-y-2 border-t p-3">
            <p className="text-xs font-medium text-muted-foreground">Create new tag</p>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Tag name"
              aria-label="New tag name"
              maxLength={50}
              className="h-8"
            />
            <div className="flex items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1" role="radiogroup" aria-label="Tag color">
                {TAG_COLORS.map((c) => (
                  <button
                    key={c}
                    type="button"
                    role="radio"
                    aria-checked={color === c}
                    aria-label={`Color ${c}`}
                    onClick={() => setColor(c)}
                    className={cn(
                      'size-5 rounded-full border-2 border-transparent transition-transform hover:scale-110',
                      color === c && 'border-foreground',
                    )}
                    style={{ backgroundColor: c }}
                  />
                ))}
              </div>
              <Button type="submit" size="sm" disabled={!name.trim() || createTag.isPending}>
                <Plus aria-hidden="true" />
                Add
              </Button>
            </div>
          </form>
        </PopoverContent>
      </Popover>
    </div>
  )
}
