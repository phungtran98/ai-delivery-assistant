import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../auth/AuthContext'
import { api } from '../api/client'

type ReportItem = {
  report_id: string
  sprint_id: number
  period_start: string
  period_end: string
  status: string
}

type ReportHistory = {
  report: { sprint_id: number; version: number; status: string; content: string; missing_sources?: string[] }
  events: { action: string; actor_id: string }[]
}

export function ReportsPage() {
  const { session } = useAuth()
  const [items, setItems] = useState<ReportItem[]>([])
  const [selected, setSelected] = useState('')
  const [history, setHistory] = useState<ReportHistory | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [sprintId, setSprintId] = useState(12)
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')

  const refresh = useCallback(async () => {
    if (!session) return
    setError(null)
    const list = await api<ReportItem[]>('/reports', session.access_token)
    setItems(list)
    if (list.length === 0) {
      setSelected('')
      setHistory(null)
      return
    }
    setSelected((prev) => (list.some((r) => r.report_id === prev) ? prev : list[0].report_id))
  }, [session])

  useEffect(() => {
    refresh().catch((err) => setError(err instanceof Error ? err.message : 'Failed to load reports.'))
  }, [refresh])

  useEffect(() => {
    if (!session || !selected) {
      setHistory(null)
      return
    }
    api<ReportHistory>(`/reports/${encodeURIComponent(selected)}/history`, session.access_token)
      .then(setHistory)
      .catch((err) => {
        setHistory(null)
        setError(err instanceof Error ? err.message : 'Failed to load report.')
      })
  }, [session, selected])

  async function generate(e: FormEvent) {
    e.preventDefault()
    if (!session || session.role !== 'member') return
    setBusy(true)
    setError(null)
    try {
      const created = await api<{ report_id: string }>('/reports/generate', session.access_token, {
        method: 'POST',
        json: {
          project_id: session.project_id,
          sprint_id: sprintId,
          period_start: periodStart,
          period_end: periodEnd,
        },
      })
      await refresh()
      setSelected(created.report_id)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Generate failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <h2>Weekly reports</h2>
      {session?.role === 'member' ? (
        <form className="inline-fields" onSubmit={generate}>
          <label>
            Sprint
            <input
              type="number"
              min={1}
              value={sprintId}
              onChange={(e) => setSprintId(Number(e.target.value))}
              required
            />
          </label>
          <label>
            Period start
            <input type="date" value={periodStart} onChange={(e) => setPeriodStart(e.target.value)} required />
          </label>
          <label>
            Period end
            <input type="date" value={periodEnd} onChange={(e) => setPeriodEnd(e.target.value)} required />
          </label>
          <button type="submit" disabled={busy}>
            Generate draft
          </button>
        </form>
      ) : null}
      <div className="inline-fields">
        <label>
          Saved report
          <select value={selected} onChange={(e) => setSelected(e.target.value)}>
            {items.length === 0 ? <option value="">No saved reports</option> : null}
            {items.map((item) => (
              <option key={item.report_id} value={item.report_id}>
                Sprint {item.sprint_id} · {item.period_start} · {item.status.replaceAll('_', ' ')}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={() => refresh().catch((err) => setError(String(err)))}>
          Refresh
        </button>
      </div>
      {error ? <p className="notice error">{error}</p> : null}
      {history ? (
        <article className="output">
          <h3>
            Sprint {history.report.sprint_id} · v{history.report.version}
          </h3>
          <p className="meta">
            {history.report.status.replaceAll('_', ' ')}
            {history.report.missing_sources?.length
              ? ` · Missing ${history.report.missing_sources.join(', ')}`
              : ''}
          </p>
          <pre>{history.report.content}</pre>
          <details>
            <summary>Review history</summary>
            <ul>
              {history.events.length === 0 ? <li>No review actions yet.</li> : null}
              {history.events.map((ev, i) => (
                <li key={i}>
                  {ev.action} · {ev.actor_id}
                </li>
              ))}
            </ul>
          </details>
        </article>
      ) : items.length === 0 ? (
        <p className="hint">Generate a draft to start (member account).</p>
      ) : null}
    </section>
  )
}