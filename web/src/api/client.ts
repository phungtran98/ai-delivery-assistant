export type Session = {
  actor_id: string
  project_id: string
  role: 'member' | 'pm' | 'admin'
  access_token: string
}

const apiPrefix = import.meta.env.VITE_API_PREFIX ?? ''

const labels: Record<string, string> = {
  report_approval_required: 'The PM must approve this version before sending.',
  report_evidence_incomplete: 'This draft is missing source evidence.',
  report_version_changed: 'This report has changed. Refresh it and try again.',
  report_sources_unverified: 'Generate a new draft with saved sources before sending.',
  report_invalid_transition: 'The report status changed. Refresh the report before trying again.',
  report_under_review: 'This version is waiting for a PM decision.',
  report_revision_evidence_mismatch: 'Use saved evidence for changed statements and keep the calculated sprint totals.',
  report_pm_required: 'A PM account is required for this action.',
  report_sources_unavailable: 'Report sources are unavailable. Check Jira and the document index.',
  report_refresh_sources_incomplete: 'Refreshing needs both Jira and indexed documents. Your existing version was kept.',
  invalid_credentials: 'Username or password is incorrect.',
}

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown
  readonly headers: Headers

  constructor(message: string, response: Response, detail: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = response.status
    this.detail = detail
    this.headers = response.headers
  }
}

export async function api<T>(
  path: string,
  token: string | null,
  init: RequestInit & { json?: unknown } = {},
): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (token) headers.Authorization = `Bearer ${token}`
  if (init.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    init.body = JSON.stringify(init.json)
    delete init.json
  }
  const response = await fetch(`${apiPrefix}${path}`, { ...init, headers, cache: 'no-store' })
  if (!response.ok) {
    const payload = (await response.json().catch(() => null)) as { detail?: unknown } | null
    const detail = payload?.detail
    const code = typeof detail === 'string'
      ? detail
      : detail && typeof detail === 'object' && 'error' in detail && typeof detail.error === 'string'
        ? detail.error
        : ''
    const fallback =
      response.status === 401
        ? code === 'invalid_credentials'
          ? labels.invalid_credentials
          : 'Session expired. Sign in again.'
        : response.status === 403
          ? 'Your account lacks permission for this action.'
          : response.status === 404 && path.startsWith('/auth/')
            ? 'Sign-in is unavailable on this server.'
            : response.status === 404
              ? 'The requested report is unavailable in your project.'
              : 'The service is temporarily unavailable.'
    throw new ApiError(labels[code] || fallback, response, detail)
  }
  return response.json() as Promise<T>
}

export async function signIn(username: string, password: string): Promise<Session> {
  const body = await api<Omit<Session, 'access_token'> & { access_token: string }>('/auth/sign-in', null, {
    method: 'POST',
    json: { username, password },
  })
  return { ...body, access_token: body.access_token }
}
