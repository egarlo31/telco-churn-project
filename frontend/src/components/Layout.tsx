import { useState } from 'react'
import type { ReactNode } from 'react'
import type { AppPage } from '../types'

const NAV_ITEMS: { id: AppPage; label: string; icon: ReactNode }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: <GridIcon /> },
  { id: 'customers', label: 'Customers', icon: <UsersIcon /> },
  { id: 'predict', label: 'Churn prediction', icon: <SparkIcon /> },
  { id: 'model', label: 'Model information', icon: <ChartIcon /> },
]

function GridIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z" />
    </svg>
  )
}
function UsersIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <circle cx="9" cy="8" r="3" />
      <path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5a3 3 0 0 1 0 6M18 14c2 .8 3 2.4 3 5" />
    </svg>
  )
}
function SparkIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM18 15l.9 2.1L21 18l-2.1.9L18 21l-.9-2.1L15 18l2.1-.9z" />
    </svg>
  )
}
function ChartIcon() {
  return (
    <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path d="M4 20V4M4 20h16" />
      <path d="M8 16v-4M12 16V8M16 16v-6" />
    </svg>
  )
}

interface LayoutProps {
  page: AppPage
  username: string
  onNavigate: (page: AppPage) => void
  onLogout: () => void
  children: ReactNode
}

export function Layout({ page, username, onNavigate, onLogout, children }: LayoutProps) {
  const [open, setOpen] = useState(false)

  const navigation = (
    <nav className="space-y-1" aria-label="Main navigation">
      {NAV_ITEMS.map((item) => (
        <button
          key={item.id}
          type="button"
          onClick={() => {
            onNavigate(item.id)
            setOpen(false)
          }}
          aria-current={page === item.id ? 'page' : undefined}
          className={`flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition ${
            page === item.id
              ? 'bg-cyan-500/10 text-cyan-300'
              : 'text-slate-400 hover:bg-slate-800/70 hover:text-slate-100'
          }`}
        >
          {item.icon}
          {item.label}
        </button>
      ))}
    </nav>
  )

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 lg:flex">
      <aside className="hidden w-64 shrink-0 border-r border-slate-800 bg-slate-950 p-4 lg:flex lg:flex-col">
        <Brand />
        <div className="mt-8 flex-1">{navigation}</div>
        <UserFooter username={username} onLogout={onLogout} />
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-slate-800 px-4 py-3 lg:hidden">
          <Brand />
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="mobile-nav"
            className="rounded-lg border border-slate-700 p-2 text-slate-300"
          >
            <span className="sr-only">Toggle navigation</span>
            <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
              <path d="M4 7h16M4 12h16M4 17h16" />
            </svg>
          </button>
        </header>

        {open && (
          <div id="mobile-nav" className="border-b border-slate-800 bg-slate-950 p-4 lg:hidden">
            {navigation}
            <div className="mt-4 border-t border-slate-800 pt-4">
              <UserFooter username={username} onLogout={onLogout} />
            </div>
          </div>
        )}

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  )
}

function Brand() {
  return (
    <div className="flex items-center gap-2">
      <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-cyan-500/15 text-sm font-bold text-cyan-300">
        TC
      </span>
      <div>
        <p className="text-sm font-semibold leading-tight">Telco Churn AI</p>
        <p className="text-[11px] text-slate-500">Retention intelligence</p>
      </div>
    </div>
  )
}

function UserFooter({ username, onLogout }: { username: string; onLogout: () => void }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <div className="min-w-0">
        <p className="truncate text-xs font-medium text-slate-300">{username}</p>
        <p className="text-[11px] text-slate-500">Signed in</p>
      </div>
      <button
        type="button"
        onClick={onLogout}
        className="rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:border-slate-500 hover:text-white"
      >
        Log out
      </button>
    </div>
  )
}
