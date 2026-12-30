import { useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import { AskPage } from '../pages/AskPage'
import { SprintPage } from '../pages/SprintPage'
import { ReportsPage } from '../pages/ReportsPage'

const tabs = [
  { id: 'ask', label: 'Knowledge Q&A' },
  { id: 'sprint', label: 'Sprint analysis' },
  { id: 'reports', label: 'Weekly reports' },
] as const

type TabId = (typeof tabs)[number]['id']

export function AppShell() {
  const { session, logout } = useAuth()
  const [tab, setTab] = useState<TabId>('ask')

  return (
    <>
      <header className="app-header">
        <h1>Delivery Assistant</h1>
        <div className="identity">
          <span>
            {session?.actor_id} · {session?.project_id} · {session?.role}
          </span>
          <button type="button" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>
      <nav className="tabs" aria-label="Project tools">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            aria-pressed={tab === t.id}
            className={tab === t.id ? 'active' : ''}
            onClick={() => setTab(t.id)}
          >
            {t.label}
          </button>
        ))}
      </nav>
      <main className={tab === 'reports' ? 'reports-main' : undefined}>
        {tab === 'ask' ? <AskPage /> : null}
        {tab === 'sprint' ? <SprintPage /> : null}
        {tab === 'reports' ? <ReportsPage /> : null}
      </main>
    </>
  )
}
