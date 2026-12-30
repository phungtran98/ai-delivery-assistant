import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    if (!/^[A-Za-z0-9_.-]{3,64}$/.test(username.trim()) || password.length < 8) {
      setError('Enter a valid username (3–64) and password (8+ characters).')
      return
    }
    setBusy(true)
    try {
      await login(username.trim(), password)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed.')
    } finally {
      setBusy(false)
      setPassword('')
    }
  }

  return (
    <div className="login-wrap">
      <form className="panel login-panel" onSubmit={onSubmit}>
        <h2>Sign in</h2>
        <p className="hint">
          Use your project username and password. The session token stays in memory only (not in local storage).
        </p>
        <label>
          Username
          <input
            autoComplete="username"
            maxLength={64}
            placeholder="e.g. phung"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            required
          />
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete="current-password"
            maxLength={128}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </label>
        {error ? (
          <p className="field-error" role="alert">
            {error}
          </p>
        ) : null}
        <button type="submit" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </button>
      </form>
    </div>
  )
}