import { useState, type FormEvent } from 'react'
import { ApiError, api } from '../../api/client'
import { ReportBadge, ReportTimeline } from './ReportContent'
import { reportPeriod } from './model'
import type { PipelineLog, ReportHistory } from './model'

type AuditView = { history: ReportHistory; pipeline: PipelineLog }

export function ReportAudit({ token }: { token: string }) {
  const [query, setQuery] = useState('')
  const [candidates, setCandidates] = useState<string[]>([])
  const [view, setView] = useState<AuditView | null>(null)
  const [tab, setTab] = useState<'pipeline' | 'history'>('pipeline')
  const [step, setStep] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function load(resolveId: () => Promise<string>) {
    setBusy(true)
    setError('')
    setView(null)
    setCandidates([])
    try {
      const id = encodeURIComponent(await resolveId())
      const [history, pipeline] = await Promise.all([
        api<ReportHistory>(`/reports/${id}/history`, token),
        api<PipelineLog>(`/reports/${id}/pipeline-log`, token),
      ])
      setView({ history, pipeline })
      setTab('pipeline')
      setStep('')
    } catch (err) {
      if (err instanceof ApiError && err.status === 409 && err.detail && typeof err.detail === 'object' &&
          'candidates' in err.detail && Array.isArray(err.detail.candidates)) {
        const matches = err.detail.candidates.filter((id): id is string => typeof id === 'string')
        setCandidates(matches)
        setError(matches.length ? 'Several reports match this prefix.' : 'Use a longer report ID prefix.')
      } else {
        setError(err instanceof Error ? err.message : 'Could not load the audit record.')
      }
    } finally {
      setBusy(false)
    }
  }

  function lookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const value = query.trim()
    if (value.length < 4) {
      setError('Enter at least four characters of the report ID.')
      return
    }
    void load(async () => {
      const result = await api<{ report_id: string }>(`/reports/lookup?${new URLSearchParams({ query: value })}`, token)
      return result.report_id
    })
  }

  const pipeline = view?.pipeline
  const steps = pipeline?.pipeline_steps.filter((item) => !step || item.step === step) ?? []
  const lines = pipeline?.pipeline_lines.filter((line) => !step || line.includes(`step=${step}`)) ?? []

  return (
    <>
      <section className="report-card">
        <h3>Audit by report ID</h3>
        <form className="report-lookup" onSubmit={lookup}>
          <label>Report ID or prefix
            <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="UUID or short report ID" maxLength={40} required />
          </label>
          <button className="report-button primary" type="submit" disabled={busy}>{busy ? 'Loading…' : 'Load audit log'}</button>
        </form>
        {error && <p className="report-error" role="alert">{error}</p>}
        {candidates.length > 0 && (
          <ul className="report-candidates">
            {candidates.map((id) => (
              <li key={id}><button className="report-button" type="button" onClick={() => void load(async () => id)}>{id}</button></li>
            ))}
          </ul>
        )}
      </section>

      {view && (
        <section className="report-card">
          <div className="report-toolbar">
            <div>
              <h3>{view.history.report.project_id} · Sprint {view.history.report.sprint_id}</h3>
              <p className="report-muted">{reportPeriod(view.history.report)} · v{view.history.report.version}</p>
            </div>
            <ReportBadge status={view.history.report.status} />
          </div>
          <p className="report-meta">Report ID <code>{view.history.report.report_id}</code></p>

          <div className="report-toggle" role="group" aria-label="Audit view">
            <button type="button" aria-pressed={tab === 'pipeline'} onClick={() => setTab('pipeline')}>Pipeline</button>
            <button type="button" aria-pressed={tab === 'history'} onClick={() => setTab('history')}>History</button>
          </div>

          {tab === 'pipeline' && pipeline ? (
            <div className="report-audit-log">
              {pipeline.generation_run_id && <p className="report-meta">Generation run <code>{pipeline.generation_run_id}</code></p>}
              {pipeline.pipeline_steps.length > 0 && (
                <div className="report-step-filter">
                  <label htmlFor="report-step-filter">Filter step</label>
                  <select id="report-step-filter" value={step} onChange={(e) => setStep(e.target.value)}>
                    <option value="">All steps</option>
                    {[...new Set(pipeline.pipeline_steps.map((item) => item.step))].map((name) => <option key={name}>{name}</option>)}
                  </select>
                </div>
              )}
              {steps.length > 0 && (
                <ul className="report-steps">
                  {steps.map((item, i) => (
                    <li key={`${item.step}-${i}`}>
                      <strong>{item.step}</strong>
                      <span>{item.outcome ?? '—'} · attempt {item.attempt ?? '—'} · {item.duration_ms == null ? '—' : `${Math.round(item.duration_ms)} ms`}</span>
                      {item.detail && <p>{item.detail}</p>}
                    </li>
                  ))}
                </ul>
              )}
              {lines.length > 0 ? <details><summary>Raw pipeline log</summary><pre>{lines.join('\n')}</pre></details>
                : steps.length === 0 && <p className="report-muted">No pipeline log available for this generation run.</p>}
            </div>
          ) : (
            <div className="report-audit-log">
              <ReportTimeline events={view.history.events} />
              {!!pipeline?.history_lines.length && <details><summary>Raw history log</summary><pre>{pipeline.history_lines.join('\n')}</pre></details>}
            </div>
          )}
        </section>
      )}
    </>
  )
}
