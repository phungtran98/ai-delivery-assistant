export type ReportStatus = 'draft' | 'awaiting_review' | 'approved' | 'rejected'

export type ReportItem = {
  report_id: string
  project_id: string
  sprint_id: number
  period_start: string
  period_end: string
  status: ReportStatus
  version: number
}

export type DocumentEvidence = {
  doc_id: string
  chunk_index: number
  source_path: string
  passage: string
}

export type JiraEvidence = {
  issue_key: string
  status: string
  due_date: string | null
  blocker: string | null
}

export type Evidence = DocumentEvidence | JiraEvidence

export type ReportVersion = {
  version: number
  status: ReportStatus
  content: string
  sources: string[]
  evidence: Evidence[]
  missing_sources: ('rag' | 'jira')[]
  created_at: string
}

export type Report = ReportItem & ReportVersion & {
  generation_run_id: string | null
}

export type ReportEvent = {
  event_id: string
  version: number
  action: 'created' | 'revised' | 'submitted' | 'approved' | 'rejected' | 'sent' | 'deleted'
  actor_id: string
  occurred_at: string
  reason: string | null
}

export type ReportHistory = {
  report: Report
  versions: ReportVersion[]
  events: ReportEvent[]
}

export type PipelineLog = {
  generation_run_id: string | null
  pipeline_steps: {
    step: string
    outcome: string | null
    attempt: number | null
    duration_ms: number | null
    detail: string | null
  }[]
  pipeline_lines: string[]
  history_lines: string[]
}

export const reportStatuses: Record<ReportStatus, string> = {
  draft: 'Draft',
  awaiting_review: 'Pending review',
  approved: 'Approved',
  rejected: 'Rejected',
}

const dateFormat = new Intl.DateTimeFormat('en-US', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })
const timeFormat = new Intl.DateTimeFormat('en-US', { dateStyle: 'medium', timeStyle: 'short' })

export function reportPeriod(item: ReportItem) {
  return dateFormat.formatRange(new Date(item.period_start), new Date(item.period_end))
}

export function eventTime(occurredAt: string) {
  return timeFormat.format(new Date(occurredAt))
}

export function evidenceRef(item: Evidence) {
  return 'doc_id' in item ? `${item.doc_id}:${item.chunk_index}` : item.issue_key
}
