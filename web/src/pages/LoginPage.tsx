import { useState, type FormEvent } from 'react'
import avatar from '../assets/avatar-bot.png'
import { useAuth } from '../auth/AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (busy) return

    setError(null)
    if (!/^[A-Za-z0-9_.-]{3,64}$/.test(username.trim())) {
      setError('Enter a username of 3–64 characters. Use letters, numbers, dots, hyphens, or underscores.')
      return
    }
    if (password.length < 8) {
      setError('Enter a password with at least 8 characters.')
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
      setShowPassword(false)
    }
  }

  return (
    <main className="login-wrap">
      <section className="login-panel" aria-labelledby="login-title">
        <header className="login-brand">
          <img src={avatar} alt="" width="44" height="44" />
          <span>AI Delivery Assistant</span>
        </header>

        <div className="login-heading">
          <h1 id="login-title">Sign in</h1>
          <p id="login-description">Use your project account to open your workspace.</p>
        </div>

        <form className="login-form" aria-describedby="login-description" aria-busy={busy} onSubmit={onSubmit}>
          <div className="login-field">
            <label htmlFor="login-username">Username</label>
            <input
              id="login-username"
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              maxLength={64}
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>

          <div className="login-field">
            <label htmlFor="login-password">Password</label>
            <div className="login-password">
              <input
                id="login-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              <button
                className="login-toggle"
                type="button"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                aria-controls="login-password"
                onClick={() => setShowPassword((visible) => !visible)}
              >
                {showPassword ? 'Hide' : 'Show'}
              </button>
            </div>
          </div>

          {error && <p className="login-error" role="alert">{error}</p>}

          <button className="login-submit" type="submit" disabled={busy}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      </section>
    </main>
  )
}
