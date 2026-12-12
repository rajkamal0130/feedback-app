import { FolderKanban, MessageSquare, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

import { formatCount } from '@/components/charts/chartUtils'
import { VolumeLineChart } from '@/components/charts/VolumeLineChart'
import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { PageWrapper } from '@/components/common/PageWrapper'
import { StatTile } from '@/components/common/StatTile'
import { Button } from '@/components/ui/button'
import { useAdminStats } from '@/hooks/useAdmin'
import { getErrorMessage } from '@/services/api'

export default function AdminDashboardPage() {
  const stats = useAdminStats()
  const s = stats.data

  return (
    <PageWrapper
      title="Admin"
      description="Platform-wide usage at a glance."
      actions={
        <Button asChild>
          <Link to="/admin/users">
            <Users aria-hidden="true" />
            Manage users
          </Link>
        </Button>
      }
    >
      {stats.isError && (
        <p role="alert" className="text-sm text-destructive">
          {getErrorMessage(stats.error)}
        </p>
      )}

      {stats.isPending ? (
        <LoadingSkeleton variant="stats" count={3} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-3">
          <StatTile label="Users" value={formatCount(s?.total_users ?? 0)} icon={<Users />} />
          <StatTile label="Projects" value={formatCount(s?.total_projects ?? 0)} icon={<FolderKanban />} />
          <StatTile label="Feedback" value={formatCount(s?.total_feedback ?? 0)} icon={<MessageSquare />} />
        </div>
      )}

      <VolumeLineChart
        data={s?.signups_per_day}
        interval="day"
        title="Signups"
        description="New user accounts per day, last 30 days"
        seriesName="Signups"
        emptyMessage="No signups in the last 30 days."
        loading={stats.isPending}
        fetching={stats.isFetching && !stats.isPending}
        error={stats.error}
        onRetry={() => void stats.refetch()}
      />
    </PageWrapper>
  )
}
