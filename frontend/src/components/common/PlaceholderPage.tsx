import { Construction } from 'lucide-react'

import { EmptyState } from '@/components/common/EmptyState'
import { PageWrapper } from '@/components/common/PageWrapper'

export interface PlaceholderPageProps {
  title: string
  description?: string
}

/** Temporary page body used by Phase 1 route stubs until the module is built. */
export function PlaceholderPage({ title, description }: PlaceholderPageProps) {
  return (
    <PageWrapper title={title} description={description}>
      <EmptyState
        icon={<Construction aria-hidden="true" />}
        title="Coming soon"
        description="This page is part of an upcoming module."
      />
    </PageWrapper>
  )
}
