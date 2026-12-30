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
  invalid_credentials: 'Username or password is incorrect.',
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
    const payload = (await response.json().catch(() => ({}))) as { detail?: string }
    const detail = typeof payload.detail === 'string' ? payload.detail : ''
    const fallback =
      response.status === 401
        ? detail === 'invalid_credentials'
          ? labels.invalid_credentials
          : 'Session expired. Sign in again.'
        : response.status === 403
          ? 'Your account lacks permission for this action.'
          : response.status === 404 && path.startsWith('/auth/')
            ? 'Sign-in is unavailable on this server.'
            : response.status === 404
              ? 'The requested report is unavailable in your project.'
              : 'The service is temporarily unavailable.'
    throw new Error(labels[detail] || fallback)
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