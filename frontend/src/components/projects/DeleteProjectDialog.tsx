import { Trash2 } from 'lucide-react'
import { useState } from 'react'

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import type { Project } from '@/types'

export interface DeleteProjectDialogProps {
  project: Pick<Project, 'id' | 'name'>
  /** Perform the delete. The dialog stays open while it runs. */
  onConfirm: () => Promise<void>
  isDeleting?: boolean
}

/** Destructive confirmation: the user must type the project name. */
export function DeleteProjectDialog({ project, onConfirm, isDeleting = false }: DeleteProjectDialogProps) {
  const [open, setOpen] = useState(false)
  const [confirmText, setConfirmText] = useState('')
  const matches = confirmText.trim() === project.name.trim()

  const handleOpenChange = (next: boolean) => {
    if (isDeleting) return
    setOpen(next)
    if (!next) setConfirmText('')
  }

  const handleDelete = async () => {
    if (!matches) return
    try {
      await onConfirm()
      setOpen(false)
      setConfirmText('')
    } catch {
      // Caller reports the error; keep the dialog open so the user can retry.
    }
  }

  return (
    <AlertDialog open={open} onOpenChange={handleOpenChange}>
      <AlertDialogTrigger asChild>
        <Button variant="destructive">
          <Trash2 aria-hidden="true" />
          Delete project
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete &ldquo;{project.name}&rdquo;?</AlertDialogTitle>
          <AlertDialogDescription>
            This permanently deletes the project, its public form, and all of its feedback. This action cannot be
            undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <div className="space-y-2">
          <Label htmlFor="delete-confirm">
            Type <span className="font-mono font-semibold">{project.name}</span> to confirm
          </Label>
          <Input
            id="delete-confirm"
            value={confirmText}
            autoComplete="off"
            onChange={(e) => setConfirmText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                void handleDelete()
              }
            }}
          />
        </div>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={isDeleting}>Cancel</AlertDialogCancel>
          <Button variant="destructive" disabled={!matches || isDeleting} onClick={() => void handleDelete()}>
            {isDeleting ? 'Deleting...' : 'Delete project'}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export default DeleteProjectDialog
