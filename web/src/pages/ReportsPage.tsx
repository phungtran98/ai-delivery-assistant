import { useEffect, useState, type FormEvent } from 'react'
import { api, type Session } from '../api/client'
import { useAuth } from '../auth/AuthContext'
import { ReportAudit } from '../features/reports/ReportAudit'
import { ReportBadge } from '../features/reports/ReportContent'
import { ReportDetail, type MutationResult } from '../features/reports/ReportDetail'
import { reportPeriod, type Report, type ReportHistory, type ReportItem } from '../features/reports/model'
import '../features/reports/reports.css'

type Load<T> = { epoch: number } & ({ data: T } | { error: string })

function workWeek() {
  const start = new Date()
  start.setDate(start.getDate() - (start.getDay() + 6) % 7)
  const end = new Date(start)
  end.setDate(end.getDate() + 4)
  const localDate = (date: Date) => [date.getFullYear(), date.getMonth() + 1, date.getDate()]
    .map((part) => String(part).padStart(2, '0')).join('-')
  return { start: localDate(start), end: localDate(end) }
}

function ProjectReports({ session, role }: { session: Session; role: 'member' | 'pm' }) {
  const { access_token: token } = session
  const [week] = useState(workWeek)
  const [sprint, setSprint] = useState('12')
  const [periodStart, setPeriodStart] = useState(week.start)
  const [periodEnd, setPeriodEnd] = useState(week.end)
  const [list, setList] = useState<Load<ReportItem[]> | null>(null)
  const [selected, setSelected] = useState('')
  const [detail, setDetail] = useState<(Load<ReportHistory> & { id: string }) | null>(null)
  const [scope, setScope] = useState<'pending' | 'all'>(role === 'pm' ? 'pending' : 'all')
  const [epoch, setEpoch] = useState(0)
  const [notice, setNotice] = useState('')
  const [generateError, setGenerateError] = useState('')
  const [busy, setBusy] = useState(false)

  const items = list && 'data' in list ? list.data : []
  const pending = items.filter((item) => item.status === 'awaiting_review')
  const visible = scope === 'pending' ? pending : items
  const active = visible.find((item) => item.report_id === selected) ?? visible[0]
  const activeId = active?.report_id
  const viewing = detail?.id === activeId && detail?.epoch === epoch ? detail : null
  const readyList = list?.epoch === epoch ? list : null

  useEffect(() => {
    const controller = new AbortController()
    void api<ReportItem[]>('/reports', token, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setList({ data, epoch }) })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setList({ error: err instanceof Error ? err.message : 'Could not load reports.', epoch })
      })
    return () => controller.abort()
  }, [epoch, token])

  useEffect(() => {
    if (!activeId) return
    const controller = new AbortController()
    void api<ReportHistory>(`/reports/${encodeURIComponent(activeId)}/history`, token, { signal: controller.signal })
      .then((data) => { if (!controller.signal.aborted) setDetail({ data, id: activeId, epoch }) })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setDetail({ error: err instanceof Error ? err.message : 'Could not load this report.', id: activeId, epoch })
      })
    return () => controller.abort()
  }, [activeId, epoch, token])

  function refresh() {
    setEpoch((value) => value + 1)
  }

  async function mutate(run: () => Promise<MutationResult>) {
    setBusy(true)
    setNotice('')
    try {
      const result = await run()
      if (result.id) setSelected(result.id)
      if (result.showAll) setScope('all')
      setNotice(result.message)
      refresh()
    } finally {
      setBusy(false)
    }
  }

  function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setGenerateError('')
    const sprintId = Number(sprint)
    if (!Number.isInteger(sprintId) || sprintId < 1 || sprintId > 2_147_483_647) {
      setGenerateError('Enter a valid sprint number.')
      return
    }
    if (!periodStart || !periodEnd || periodEnd < periodStart) {
      setGenerateError('Choose an end date on or after the start date.')
      return
    }
    void mutate(async () => {
      const draft = await api<Report>('/reports/generate', token, {
        method: 'POST',
        json: { project_id: session.project_id, sprint_id: sprintId, period_start: periodStart, period_end: periodEnd },
      })
      return { id: draft.report_id, message: `Sprint ${draft.sprint_id} draft generated.` }
    }).catch((err: unknown) => setGenerateError(err instanceof Error ? err.message : 'Could not generate a draft.'))
  }

  return (
    <>
      {role === 'member' && (
        <section className="report-card">
          <h3>Create draft</h3>
          <form className="report-generate" onSubmit={generate}>
            <label className="report-sprint-field">Sprint
              <input type="number" min={1} max={2_147_483_647} step={1} required value={sprint} onChange={(event) => setSprint(event.target.value)} />
            </label>
            <label>Period start
              <input type="date" required value={periodStart} onChange={(event) => setPeriodStart(event.target.value)} />
            </label>
            <label>Period end
              <input type="date" required min={periodStart} value={periodEnd} onChange={(event) => setPeriodEnd(event.target.value)} />
            </label>
            <button className="report-button primary" type="submit" disabled={busy}>Generate draft</button>
          </form>
          {generateError && <p className="report-error" role="alert">{generateError}</p>}
        </section>
      )}

      {busy && <p className="report-feedback" role="status">Working on the report…</p>}
      {notice && <p className="report-feedback" role="status">{notice}</p>}

      <div className="report-layout">
        <section className="report-card report-list" aria-label="Saved reports" aria-busy={!readyList}>
          <div className="report-toolbar">
            <h3>Reports</h3>
            <button className="report-button" type="button" onClick={refresh} disabled={busy || !readyList}>Refresh</button>
          </div>
          {role === 'pm' && (
            <div className="report-toggle" role="group" aria-label="Filter reports">
              <button type="button" aria-pressed={scope === 'pending'} onClick={() => setScope('pending')} disabled={busy}>Pending ({pending.length})</button>
              <button type="button" aria-pressed={scope === 'all'} onClick={() => setScope('all')} disabled={busy}>All ({items.length})</button>
            </div>
          )}
          {readyList && 'error' in readyList ? <p className="report-error" role="alert">{readyList.error}</p>
            : !readyList && visible.length === 0 ? <p className="report-muted" role="status">Loading reports…</p>
              : visible.length === 0 ? <p className="report-muted">{scope === 'pending' ? 'No reports awaiting review.' : 'No reports saved for this project.'}</p>
                : (
                  <ul className="report-list-items">
                    {visible.map((item) => (
                      <li key={item.report_id}>
                        <button type="button" onClick={() => setSelected(item.report_id)} aria-pressed={activeId === item.report_id} disabled={busy}>
                          <span className="report-list-title"><strong>Sprint {item.sprint_id} · v{item.version}</strong><ReportBadge status={item.status} /></span>
                          <span className="report-list-date">{reportPeriod(item)}</span>
                          <code title={item.report_id}>#{item.report_id.slice(0, 8)}</code>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
        </section>

        {activeId && (
          viewing && 'data' in viewing
            ? <ReportDetail key={activeId} history={viewing.data} role={role} token={token} busy={busy} mutate={mutate} />
            : <section className="report-card">
                {viewing && 'error' in viewing ? <p className="report-error" role="alert">{viewing.error}</p>
                  : <p className="report-muted" role="status">Loading report…</p>}
              </section>
        )}
      </div>
    </>
  )
}

export function ReportsPage() {
  const { session } = useAuth()
  if (!session) return null

  return (
    <div className="reports-workspace">
      <h2>Weekly reports</h2>
      {session.role === 'admin'
        ? <ReportAudit token={session.access_token} />
        : <ProjectReports session={session} role={session.role} />}
    </div>
  )
}
