import { AnimatePresence, m } from 'framer-motion'
import { LogOut, Menu, MessageSquareHeart, Settings, UserRound, X } from 'lucide-react'
import { Suspense, useState, type ReactNode } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'

import { LoadingSkeleton } from '@/components/common/LoadingSkeleton'
import { accountNavItems, adminNavItems, mainNavItems, type NavItem } from '@/components/layout/navigation'
import { Avatar, AvatarFallback } from '@/components/ui/avatar'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { cn } from '@/lib/utils'

export interface AppLayoutUser {
  full_name: string
  email: string
}

export interface AppLayoutProps {
  /** Show the Admin section in the sidebar. */
  isAdmin?: boolean
  /** Current user for the topbar menu (null/undefined → generic avatar). */
  user?: AppLayoutUser | null
  /** Called when the user picks "Log out". */
  onLogout?: () => void
  /** Optional content; defaults to the nested route `<Outlet />`. */
  children?: ReactNode
}

function initials(user: AppLayoutUser | null | undefined): string {
  const source = user?.full_name?.trim() || user?.email || ''
  const parts = source.split(/\s+/).filter(Boolean)
  if (parts.length === 0) return 'U'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

function SidebarLink({ item, onNavigate }: { item: NavItem; onNavigate?: () => void }) {
  const Icon = item.icon
  return (
    <NavLink
      to={item.to}
      end={item.end}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          'group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors',
          isActive
            ? 'bg-gradient-to-r from-violet-600/10 to-pink-500/10 text-violet-700 dark:text-violet-300'
            : 'text-muted-foreground hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
        )
      }
    >
      <Icon className="size-4 shrink-0" aria-hidden="true" />
      <span>{item.label}</span>
    </NavLink>
  )
}

function SidebarSection({
  title,
  items,
  onNavigate,
}: {
  title?: string
  items: NavItem[]
  onNavigate?: () => void
}) {
  return (
    <div className="space-y-1">
      {title && (
        <p className="px-3 pb-1 text-xs font-semibold tracking-wider text-muted-foreground/70 uppercase">{title}</p>
      )}
      {items.map((item) => (
        <SidebarLink key={item.to} item={item} onNavigate={onNavigate} />
      ))}
    </div>
  )
}

function SidebarContent({ isAdmin, onNavigate }: { isAdmin: boolean; onNavigate?: () => void }) {
  return (
    <div className="flex h-full flex-col gap-6 px-3 py-4">
      <Link to="/dashboard" onClick={onNavigate} className="flex items-center gap-2 px-3">
        <span className="flex size-8 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-pink-500 text-white">
          <MessageSquareHeart className="size-4" aria-hidden="true" />
        </span>
        <span className="text-lg font-bold tracking-tight">FeedbackHub</span>
      </Link>
      <nav aria-label="Main" className="flex flex-1 flex-col gap-6">
        <SidebarSection items={mainNavItems} onNavigate={onNavigate} />
        {isAdmin && <SidebarSection title="Admin" items={adminNavItems} onNavigate={onNavigate} />}
        <SidebarSection title="Account" items={accountNavItems} onNavigate={onNavigate} />
      </nav>
    </div>
  )
}

/** Authenticated app shell: sidebar + topbar + routed content. */
export function AppLayout({ isAdmin = false, user, onLogout, children }: AppLayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const closeMobile = () => setMobileOpen(false)

  return (
    <div className="min-h-screen bg-muted/30">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r bg-sidebar lg:block">
        <SidebarContent isAdmin={isAdmin} />
      </aside>

      {/* Mobile sidebar */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <m.div
              key="backdrop"
              className="fixed inset-0 z-40 bg-black/40 lg:hidden"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={closeMobile}
            />
            <m.aside
              key="drawer"
              className="fixed inset-y-0 left-0 z-50 w-64 border-r bg-sidebar lg:hidden"
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: 'tween', duration: 0.2 }}
            >
              <Button
                variant="ghost"
                size="icon"
                className="absolute top-4 right-2"
                onClick={closeMobile}
                aria-label="Close navigation"
              >
                <X />
              </Button>
              <SidebarContent isAdmin={isAdmin} onNavigate={closeMobile} />
            </m.aside>
          </>
        )}
      </AnimatePresence>

      <div className="flex min-h-screen flex-col lg:pl-64">
        {/* Topbar */}
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b bg-background/80 px-4 backdrop-blur sm:px-6">
          <Button
            variant="ghost"
            size="icon"
            className="lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <Menu />
          </Button>
          <div className="flex-1" />
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="ghost" className="h-10 gap-2 rounded-full px-1.5 sm:pr-3" aria-label="User menu">
                <Avatar className="size-8">
                  <AvatarFallback className="bg-gradient-to-br from-violet-600 to-pink-500 text-xs font-semibold text-white">
                    {initials(user)}
                  </AvatarFallback>
                </Avatar>
                <span className="hidden max-w-40 truncate text-sm font-medium sm:inline">
                  {user?.full_name || user?.email || 'Account'}
                </span>
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
              {user && (
                <>
                  <DropdownMenuLabel className="flex flex-col">
                    <span className="truncate">{user.full_name}</span>
                    <span className="truncate text-xs font-normal text-muted-foreground">{user.email}</span>
                  </DropdownMenuLabel>
                  <DropdownMenuSeparator />
                </>
              )}
              <DropdownMenuItem asChild>
                <Link to="/profile">
                  <UserRound /> Profile
                </Link>
              </DropdownMenuItem>
              <DropdownMenuItem asChild>
                <Link to="/settings">
                  <Settings /> Settings
                </Link>
              </DropdownMenuItem>
              <DropdownMenuSeparator />
              <DropdownMenuItem variant="destructive" disabled={!onLogout} onSelect={() => onLogout?.()}>
                <LogOut /> Log out
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
          {/* Lazy pages suspend here, so the sidebar/topbar stay visible while a page loads. */}
          <Suspense fallback={<LoadingSkeleton variant="page" />}>{children ?? <Outlet />}</Suspense>
        </main>
      </div>
    </div>
  )
}
