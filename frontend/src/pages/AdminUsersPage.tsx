import { format, parseISO } from 'date-fns'
import { ChevronLeft, ChevronRight, Search, Users } from 'lucide-react'
import { useEffect, useState } from 'react'
import { toast } from 'sonner'

import { EmptyState } from '@/components/common/EmptyState'
import { GlassCard } from '@/components/common/GlassCard'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from '@/components/ui/alert-dialog'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Switch } from '@/components/ui/switch'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useAdminUsers, useUpdateAdminUser } from '@/hooks/useAdmin'
import { useAuth } from '@/hooks/useAuth'
import { getErrorMessage } from '@/services/api'
import type { AdminUserUpdate, User } from '@/types'

const PAGE_SIZE = 20
const SEARCH_DEBOUNCE_MS = 300

interface PendingChange {
  user: User
  change: AdminUserUpdate
}

function describeChange({ user, change }: PendingChange): { title: string; body: string; action: string } {
  const who = user.full_name || user.email
  if (change.is_active === false) {
    return {
      title: `Deactivate ${who}?`,
      body: `${user.email} will be signed out and unable to log in until reactivated.`,
      action: 'Deactivate',
    }
  }
  if (change.is_admin === true) {
    return {
      title: `Make ${who} an admin?`,
      body: `${user.email} will be able to manage every user on the platform.`,
      action: 'Grant admin',
    }
  }
  return {
    title: `Remove admin from ${who}?`,
    body: `${user.email} will lose access to the admin panel.`,
    action: 'Remove admin',
  }
}

function formatJoined(iso: string): string {
  const d = parseISO(iso)
  return Number.isNaN(d.getTime()) ? '' : format(d, 'MMM d, yyyy')
}

export default function AdminUsersPage() {
  const { user: currentUser } = useAuth()
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)
  const [pending, setPending] = useState<PendingChange | null>(null)

  useEffect(() => {
    const t = window.setTimeout(() => setQuery(search.trim()), SEARCH_DEBOUNCE_MS)
    return () => window.clearTimeout(t)
  }, [search])

  const users = useAdminUsers({ q: query || undefined, page, page_size: PAGE_SIZE })
  const update = useUpdateAdminUser()

  const total = users.data?.total ?? 0
  const pageSize = users.data?.page_size ?? PAGE_SIZE
  const totalPages = Math.max(1, Math.ceil(total / pageSize))

  function apply(user: User, change: AdminUserUpdate) {
    update.mutate(
      { id: user.id, data: change },
      {
        onSuccess: (updated) => toast.success(`Updated ${updated.email}`),
        onError: (err) => toast.error(getErrorMessage(err)),
      },
    )
  }

  function requestChange(user: User, change: AdminUserUpdate) {
    // Re-activating is harmless; deactivating or changing admin needs confirmation.
    if (change.is_active === true) apply(user, change)
    else setPending({ user, change })
  }

  const dialog = pending ? describeChange(pending) : null

  return (
    <PageWrapper title="Users" description="Search, activate and promote users.">
      <div className="relative max-w-sm">
        <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" aria-hidden="true" />
        <Input
          type="search"
          placeholder="Search by email or name"
          aria-label="Search users"
          className="pl-9"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
      </div>

      {users.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getErrorMessage(users.error)}
        </p>
      )}

      {users.isPending ? (
        <LoadingSkeleton variant="table" count={8} />
      ) : (users.data?.items.length ?? 0) === 0 ? (
        <EmptyState
          title="No users found"
          description={query ? `Nothing matches “${query}”.` : undefined}
          icon={<Users aria-hidden="true" />}
        />
      ) : (
        <GlassCard hoverable={false} noPadding className="overflow-hidden">
          <Table className={users.isFetching ? 'opacity-60 transition-opacity' : 'transition-opacity'}>
            <TableHeader>
              <TableRow>
                <TableHead>Email</TableHead>
                <TableHead>Name</TableHead>
                <TableHead>Role</TableHead>
                <TableHead>Status</TableHead>
                <TableHead>Joined</TableHead>
                <TableHead className="text-center">Active</TableHead>
                <TableHead className="text-center">Admin</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {users.data?.items.map((u) => {
                const isSelf = currentUser?.id === u.id
                const busy = update.isPending && update.variables?.id === u.id
                return (
                  <TableRow key={u.id}>
                    <TableCell className="font-medium">
                      {u.email}
                      {isSelf && <span className="ml-2 text-xs text-muted-foreground">(you)</span>}
                    </TableCell>
                    <TableCell>{u.full_name}</TableCell>
                    <TableCell>
                      <Badge variant={u.is_admin ? 'default' : 'secondary'}>{u.is_admin ? 'Admin' : 'User'}</Badge>
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant="outline"
                        className={
                          u.is_active
                            ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300'
                            : 'border-zinc-500/20 bg-zinc-500/10 text-zinc-700 dark:text-zinc-300'
                        }
                      >
                        {u.is_active ? 'Active' : 'Inactive'}
                      </Badge>
                    </TableCell>
                    <TableCell className="tabular-nums">{formatJoined(u.created_at)}</TableCell>
                    <TableCell className="text-center">
                      <Switch
                        checked={u.is_active}
                        disabled={isSelf || busy}
                        aria-label={`Active: ${u.email}`}
                        title={isSelf ? 'You cannot deactivate yourself' : undefined}
                        onCheckedChange={(checked) => requestChange(u, { is_active: checked })}
                      />
                    </TableCell>
                    <TableCell className="text-center">
                      <Switch
                        checked={u.is_admin}
                        disabled={isSelf || busy}
                        aria-label={`Admin: ${u.email}`}
                        title={isSelf ? 'You cannot change your own admin role' : undefined}
                        onCheckedChange={(checked) => requestChange(u, { is_admin: checked })}
                      />
                    </TableCell>
                  </TableRow>
                )
              })}
            </TableBody>
          </Table>
        </GlassCard>
      )}

      {total > 0 && (
        <nav aria-label="Pagination" className="flex items-center justify-between gap-2 text-sm">
          <span className="text-muted-foreground">
            {total} user{total === 1 ? '' : 's'} · Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
              <ChevronLeft aria-hidden="true" />
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
              <ChevronRight aria-hidden="true" />
            </Button>
          </div>
        </nav>
      )}

      <AlertDialog open={pending !== null} onOpenChange={(open) => !open && setPending(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{dialog?.title}</AlertDialogTitle>
            <AlertDialogDescription>{dialog?.body}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              variant={pending?.change.is_active === false ? 'destructive' : 'default'}
              onClick={() => {
                if (pending) apply(pending.user, pending.change)
                setPending(null)
              }}
            >
              {dialog?.action}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </PageWrapper>
  )
}
