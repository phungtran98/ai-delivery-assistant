import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/AuthContext'
import { api } from '../api/client'

type SprintResponse = { final_text: string }

export function SprintPage() {
  const { session } = useAuth()
  const [question, setQuestion] = useState('Which issues are blocked in sprint 12?')
  const [text, setText] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!session) return
    setBusy(true)
    setError(null)
    try {
      const result = await api<SprintResponse>('/sprint-analysis', session.access_token, {
        method: 'POST',
        json: { question: question.trim(), project_id: session.project_id },
      })
      setText(result.final_text)
    } catch (err) {
      setText(null)
      setError(err instanceof Error ? err.message : 'Request failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <h2>Sprint analysis</h2>
      <form onSubmit={onSubmit}>
        <label>
          Question
          <textarea
            maxLength={1000}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            required
          />
        </label>
        <button type="submit" disabled={busy}>
          Analyze sprint
        </button>
      </form>
      {error ? <p className="notice error">{error}</p> : null}
      {text ? (
        <div className="output">
          <pre>{text}</pre>
        </div>
      ) : null}
    </section>
  )
}