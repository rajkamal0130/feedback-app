import { Trash2 } from 'lucide-react'
import { useState } from 'react'
import { toast } from 'sonner'

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Button } from '@/components/ui/button'
import { useDeleteFeedback } from '@/hooks/useFeedback'
import { getErrorMessage } from '@/services/api'

export interface DeleteFeedbackDialogProps {
  feedbackId: number
  feedbackTitle: string
  /** Called after a successful delete (e.g. navigate back to the inbox). */
  onDeleted?: () => void
}

/** "Delete" button with a confirmation dialog. */
export function DeleteFeedbackDialog({ feedbackId, feedbackTitle, onDeleted }: DeleteFeedbackDialogProps) {
  const [open, setOpen] = useState(false)
  const deleteFeedback = useDeleteFeedback()

  const confirm = () => {
    deleteFeedback.mutate(feedbackId, {
      onSuccess: () => {
        toast.success('Feedback deleted')
        setOpen(false)
        onDeleted?.()
      },
      onError: (err) => toast.error(getErrorMessage(err)),
    })
  }

  return (
    <AlertDialog open={open} onOpenChange={setOpen}>
      <AlertDialogTrigger asChild>
        <Button variant="outline" size="sm" className="text-destructive hover:text-destructive">
          <Trash2 aria-hidden="true" />
          Delete
        </Button>
      </AlertDialogTrigger>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this feedback?</AlertDialogTitle>
          <AlertDialogDescription>
            “{feedbackTitle}” will be permanently deleted. This cannot be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel disabled={deleteFeedback.isPending}>Cancel</AlertDialogCancel>
          <AlertDialogAction
            variant="destructive"
            disabled={deleteFeedback.isPending}
            onClick={(event) => {
              event.preventDefault()
              confirm()
            }}
          >
            {deleteFeedback.isPending ? 'Deleting…' : 'Delete'}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}
