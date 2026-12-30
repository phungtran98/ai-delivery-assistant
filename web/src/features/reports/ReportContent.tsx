import { useId } from 'react'
import Markdown from 'react-markdown'
import { eventTime, evidenceRef, reportStatuses } from './model'
import type { Evidence, ReportEvent, ReportStatus } from './model'

export function ReportBadge({ status }: { status: ReportStatus | 'sent' }) {
  return <span className="report-badge" data-status={status}>{status === 'sent' ? 'Sent (simulation)' : reportStatuses[status]}</span>
}

export function ReportTimeline({ events }: { events: ReportEvent[] }) {
  if (!events.length) return <p className="report-muted">No review actions yet.</p>

  return (
    <ol className="report-timeline">
      {[...events].reverse().map((event) => (
        <li key={event.event_id}>
          <div className="report-timeline-head">
            <strong>{event.action} · v{event.version}</strong>
            <time dateTime={event.occurred_at}>{eventTime(event.occurred_at)}</time>
          </div>
          <span>{event.actor_id}</span>
          {event.reason && <p>{event.reason}</p>}
        </li>
      ))}
    </ol>
  )
}

export function ReportContent({ content, evidence }: { content: string; evidence: Evidence[] }) {
  const prefix = `report-evidence-${useId().replaceAll(':', '')}-`
  const refs = new Map(evidence.map((item, index) => [evidenceRef(item), `${prefix}${index}`]))
  const markdown = content
    .replace(/^# (?:Weekly Status Report|Báo cáo tuần) — [^\n]+\n\s*(?:Reporting period|Kỳ báo cáo):[^\n]+\n*/, '')
    .replace(/\[([A-Z0-9,: -]+)\](\.?)[ \t]*$/gm, (original, references: string, punctuation: string) => {
      const items = [...new Set(references.split(',').map((ref) => ref.trim()))]
      if (items.some((ref) => !refs.has(ref))) return original
      return items.map((ref) => `[${ref}](#${refs.get(ref)})`).join(' ') + punctuation
    })

  return (
    <div className="report-reading">
      <div className="report-markdown">
        <Markdown
          skipHtml
          components={{
            a: ({ href, children }) => {
              if (!href?.startsWith(`#${prefix}`)) return <span>{children}</span>
              return (
                <a className="report-citation" href={href} onClick={() => {
                  const source = document.getElementById(href.slice(1))
                  if (source instanceof HTMLDetailsElement) source.open = true
                }}>
                  {children}
                </a>
              )
            },
            img: ({ alt }) => alt ? <span>{alt}</span> : null,
          }}
        >
          {markdown}
        </Markdown>
      </div>

      <aside className="report-evidence" aria-label="Saved evidence">
        <h4>Saved evidence ({evidence.length})</h4>
        {evidence.length === 0 && <p className="report-muted">No evidence saved for this version.</p>}
        {evidence.map((item, index) => (
          <details className="report-source" id={`${prefix}${index}`} key={`${evidenceRef(item)}-${index}`}>
            <summary><strong>{evidenceRef(item)}</strong><span>{'doc_id' in item ? 'Document' : 'Jira issue'}</span></summary>
            {'doc_id' in item ? (
              <div className="report-source-body">
                <small>{item.source_path}</small>
                <p>{item.passage}</p>
              </div>
            ) : (
              <div className="report-source-body">
                <div>Status · {item.status}</div>
                <div>Due · {item.due_date ?? '—'}</div>
                {item.blocker && <p>{item.blocker}</p>}
              </div>
            )}
          </details>
        ))}
      </aside>
    </div>
  )
}
