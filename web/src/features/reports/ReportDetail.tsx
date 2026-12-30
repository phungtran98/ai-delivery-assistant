import { useState, type FormEvent } from 'react'
import { createTwoFilesPatch } from 'diff'
import { ApiError, api } from '../../api/client'
import { ReportBadge, ReportContent, ReportTimeline } from './ReportContent'
import { evidenceRef, eventTime, reportPeriod } from './model'
import type { JiraEvidence, Report, ReportHistory } from './model'

type ReviewAction = 'submit' | 'approve' | 'reject' | 'send'
type Panel = 'edit' | 'regenerate' | 'submit' | 'decision' | 'send' | 'delete'

export type MutationResult = { message: string; id?: string; showAll?: boolean }
export type ReportMutation = (run: () => Promise<MutationResult>) => Promise<void>

type Props = {
  history: ReportHistory
  role: 'member' | 'pm'
  token: string
  busy: boolean
  mutate: ReportMutation
}

const actionMessages: Record<ReviewAction, string> = {
  submit: 'Version submitted for PM review.',
  approve: 'Version approved.',
  reject: 'Version rejected.',
  send: 'Simulated send recorded.',
}

const revisionErrors: Record<string, string> = {
  sprint_totals: 'Keep the system-calculated sprint metrics unchanged.',
  missing_citation: 'Add a citation from this version’s saved sources at the end of the edited line.',
  unknown_citation: 'The edited line cites evidence outside this version.',
  unsupported_fact: 'The date, issue key or status in the edited line does not match the cited evidence.',
}

function confirmation(panel: Panel) {
  switch (panel) {
    case 'submit': return ['Submit for review', 'Editing is paused while the PM reviews this version.', 'Confirm submission']
    case 'send': return ['Simulate send', 'Record a simulated send for this approved version.', 'Confirm simulated send']
    case 'delete': return ['Delete this report?', 'It will leave the list. Its audit history is retained.', 'Delete report']
    case 'regenerate': return ['Generate a new version', 'Fetch the latest Jira issues and project documents to create a draft.', 'Generate new version']
    default: return ['', '', '']
  }
}

export function ReportDetail({ history, role, token, busy, mutate }: Props) {
  const report = history.report
  const [selectedVersion, setSelectedVersion] = useState(report.version)
  const [panel, setPanel] = useState<Panel | null>(null)
  const [draft, setDraft] = useState(report.content)
  const [note, setNote] = useState('')
  const [error, setError] = useState('')
  const [errorLine, setErrorLine] = useState<number | null>(null)

  const version = history.versions.find((item) => item.version === selectedVersion) ?? report
  const current = version.version === report.version
  const sent = history.events.some((event) => event.version === version.version && event.action === 'sent')
  const submission = [...history.events].reverse().find((event) => event.version === version.version && event.action === 'submitted')
  const previous = history.versions.find((item) => item.version === version.version - 1)
  const missing = version.missing_sources
  const complete = version.evidence.length > 0 && missing.length === 0
  const issues = version.evidence.filter((item): item is JiraEvidence => 'issue_key' in item)
  const showMetrics = !missing.includes('jira') && (issues.length > 0 || Boolean(report.generation_run_id && version.evidence.length))
  const metrics = [
    { label: 'Issues', value: issues.length },
    { label: 'Done', value: issues.filter((issue) => issue.status === 'Done').length },
    { label: 'Overdue', value: issues.filter((issue) => issue.due_date && issue.due_date < report.period_end && issue.status !== 'Done').length },
    { label: 'Blocked', value: issues.filter((issue) => issue.blocker).length },
  ]
  const path = `/reports/${encodeURIComponent(report.report_id)}`

  function clearError() {
    setError('')
    setErrorLine(null)
  }

  function show(next: Panel) {
    clearError()
    if (next === 'edit') setDraft(report.content)
    if (next === 'decision') setNote('')
    setPanel(next)
  }

  function close() {
    setPanel(null)
    clearError()
  }

  function run(operation: () => Promise<MutationResult>) {
    clearError()
    void mutate(operation).catch((err: unknown) => {
      if (err instanceof ApiError && err.detail === 'report_revision_evidence_mismatch') {
        const reason = err.headers.get('X-Report-Revision-Reason')
        const line = Number(err.headers.get('X-Report-Revision-Line'))
        setError(reason && revisionErrors[reason] ? revisionErrors[reason] : err.message)
        if (Number.isInteger(line) && line > 0) setErrorLine(line)
      } else {
        setError(err instanceof Error ? err.message : 'The report request failed.')
      }
    })
  }

  function action(name: ReviewAction) {
    run(async () => {
      await api(`${path}/actions`, token, {
        method: 'POST',
        json: { version: report.version, action: name, reason: name === 'approve' || name === 'reject' ? note.trim() || null : null },
      })
      return { message: actionMessages[name], id: report.report_id, showAll: name === 'approve' || name === 'reject' }
    })
  }

  function confirmAction() {
    if (panel === 'submit' || panel === 'send') action(panel)
    if (panel === 'delete') {
      run(async () => {
        await api(`${path}?version=${report.version}`, token, { method: 'DELETE' })
        return { message: 'Report deleted.' }
      })
    }
    if (panel === 'regenerate') {
      run(async () => {
        const next = await api<Report>(`${path}/regenerate?version=${report.version}`, token, { method: 'POST' })
        return { message: `New draft v${next.version} generated.`, id: next.report_id }
      })
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    run(async () => {
      const next = await api<Report>(path, token, { method: 'PATCH', json: { version: report.version, content: draft } })
      return { message: `Report saved as v${next.version}.`, id: next.report_id }
    })
  }

  const [actionTitle, actionHint, confirmLabel] = panel ? confirmation(panel) : ['', '', '']
  const revisionLine = errorLine ? draft.split(/\r?\n/)[errorLine - 1] : undefined

  return (
    <article className="report-card report-detail" aria-busy={busy}>
      <header className="report-toolbar report-detail-heading">
        <div>
          <h3>{report.project_id} · Sprint {report.sprint_id}</h3>
          <p className="report-muted">{reportPeriod(report)}</p>
          <p className="report-meta">Report ID <code>{report.report_id}</code></p>
          {current && report.generation_run_id && <p className="report-meta">Generation run <code>{report.generation_run_id}</code></p>}
        </div>
        <div className="report-version">
          <ReportBadge status={sent ? 'sent' : version.status} />
          {history.versions.length > 1 ? (
            <div>
              <label htmlFor="report-version-select">Version</label>
              <select id="report-version-select" value={version.version} disabled={busy} onChange={(event) => {
                setSelectedVersion(Number(event.target.value))
                close()
              }}>
                {[...history.versions].sort((a, b) => b.version - a.version).map((item) => (
                  <option key={item.version} value={item.version}>v{item.version}{item.version === report.version ? ' (current)' : ''}</option>
                ))}
              </select>
            </div>
          ) : <span className="report-muted">v{version.version}</span>}
        </div>
      </header>

      {showMetrics && (
        <dl className="report-metrics">
          {metrics.map((metric) => <div key={metric.label}><dt>{metric.label}</dt><dd>{metric.value}</dd></div>)}
        </dl>
      )}
      {submission && <p className="report-muted">Submitted by {submission.actor_id} · {eventTime(submission.occurred_at)}</p>}
      {!complete && <p className="report-warning">Sending is blocked while source evidence is missing{missing.length ? `: ${missing.map((source) => source === 'rag' ? 'project documents' : 'Jira').join(', ')}.` : '.'}</p>}

      {current && (
        <div className="report-review-controls">
          <div className="report-actions">
            {report.status === 'draft' && <button className="report-button primary" type="button" onClick={() => show('submit')} disabled={busy}>Submit for review</button>}
            {report.status === 'awaiting_review' && role === 'pm' && <button className="report-button primary" type="button" onClick={() => show('decision')} disabled={busy}>Approve / Reject</button>}
            {role === 'pm' && report.status === 'approved' && !sent && complete && report.generation_run_id && (
              <button className="report-button primary" type="button" onClick={() => show('send')} disabled={busy}>Simulate send</button>
            )}
            {report.status !== 'awaiting_review' && <button className="report-button" type="button" onClick={() => show('edit')} disabled={busy}>Edit draft</button>}
            {report.status !== 'awaiting_review' && role === 'member' && <button className="report-button" type="button" onClick={() => show('regenerate')} disabled={busy}>Regenerate</button>}
            {role === 'pm' && <button className="report-button danger" type="button" onClick={() => show('delete')} disabled={busy}>Delete</button>}
          </div>

          {role === 'member' && report.status === 'awaiting_review' && <p className="report-muted">Waiting for a PM decision.</p>}
          {role === 'pm' && report.status === 'approved' && !sent && complete && !report.generation_run_id && <p className="report-warning">Simulated sending requires a server-generated draft.</p>}

          {panel === 'edit' && (
            <form className="report-action-panel" onSubmit={save}>
              <label>Draft text
                <textarea value={draft} onChange={(event) => setDraft(event.target.value)} disabled={busy} required />
              </label>
              {report.evidence.length > 0 && (
                <details className="report-disclosure">
                  <summary>Saved citation IDs</summary>
                  <p className="report-muted">Cite saved evidence at the end of changed statements.</p>
                  <div className="report-citation-list">
                    {[...new Set(report.evidence.map(evidenceRef))].map((ref) => <code key={ref}>[{ref}]</code>)}
                  </div>
                </details>
              )}
              <div className="report-actions">
                <button className="report-button" type="button" onClick={close} disabled={busy}>Cancel</button>
                <button className="report-button primary" type="submit" disabled={busy || !draft.trim() || draft === report.content}>Save revision</button>
              </div>
              {error && (
                <div className="report-error" role="alert">
                  {errorLine && `Line ${errorLine}. `}{error}
                  {revisionLine && <code>{revisionLine}</code>}
                </div>
              )}
            </form>
          )}

          {panel === 'decision' && (
            <div className="report-action-panel">
              <label>Review note (optional)
                <input value={note} onChange={(event) => setNote(event.target.value)} disabled={busy} />
              </label>
              <div className="report-actions">
                <button className="report-button" type="button" onClick={close} disabled={busy}>Cancel</button>
                <button className="report-button danger" type="button" onClick={() => action('reject')} disabled={busy}>Confirm rejection</button>
                <button className="report-button primary" type="button" onClick={() => action('approve')} disabled={busy}>Confirm approval</button>
              </div>
              {error && <p className="report-error" role="alert">{error}</p>}
            </div>
          )}

          {actionTitle && (
            <div className="report-action-panel">
              <h4>{actionTitle}</h4>
              <p className="report-muted">{actionHint}</p>
              <div className="report-actions">
                <button className="report-button" type="button" onClick={close} disabled={busy}>Cancel</button>
                <button className={`report-button ${panel === 'delete' ? 'danger' : 'primary'}`} type="button" onClick={confirmAction} disabled={busy}>
                  {busy ? 'Working…' : confirmLabel}
                </button>
              </div>
              {error && <p className="report-error" role="alert">{error}</p>}
            </div>
          )}
        </div>
      )}

      {role === 'pm' && previous && (
        <details className="report-disclosure report-version-diff">
          <summary>Changes since v{previous.version}</summary>
          <pre>{previous.content === version.content
            ? 'No content changes.'
            : createTwoFilesPatch(`v${previous.version}`, `v${version.version}`, previous.content, version.content)}</pre>
        </details>
      )}

      <ReportContent content={version.content} evidence={version.evidence} />
      <details className="report-disclosure report-history">
        <summary>Review history ({history.events.length})</summary>
        <ReportTimeline events={history.events} />
      </details>
    </article>
  )
}
