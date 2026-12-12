import { FolderKanban, LayoutDashboard, Settings, Shield, UserRound, Users, type LucideIcon } from 'lucide-react'

export interface NavItem {
  label: string
  to: string
  icon: LucideIcon
  /** Only render for admins. */
  adminOnly?: boolean
  /** Match the route exactly (NavLink `end`). */
  end?: boolean
}

export const mainNavItems: NavItem[] = [
  { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard },
  { label: 'Projects', to: '/projects', icon: FolderKanban },
]

export const adminNavItems: NavItem[] = [
  { label: 'Admin overview', to: '/admin', icon: Shield, adminOnly: true, end: true },
  { label: 'Users', to: '/admin/users', icon: Users, adminOnly: true },
]

export const accountNavItems: NavItem[] = [
  { label: 'Profile', to: '/profile', icon: UserRound },
  { label: 'Settings', to: '/settings', icon: Settings },
]
