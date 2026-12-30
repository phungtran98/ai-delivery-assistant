import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth/AuthContext'
import { api } from '../api/client'

type AskResponse = {
  answer: string
  sources: string[]
  citations?: { doc_id: string; passage: string }[]
}

export function AskPage() {
  const { session } = useAuth()
  const [question, setQuestion] = useState('What is the UAT sign-off date?')
  const [answer, setAnswer] = useState<string | null>(null)
  const [citations, setCitations] = useState<AskResponse['citations']>([])
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function onSubmit(e: FormEvent) {
    e.preventDefault()
    if (!session) return
    setBusy(true)
    setError(null)
    try {
      const result = await api<AskResponse>('/ask', session.access_token, {
        method: 'POST',
        json: { question: question.trim(), project_id: session.project_id },
      })
      setAnswer(result.answer)
      setCitations(result.citations || [])
    } catch (err) {
      setAnswer(null)
      setCitations([])
      setError(err instanceof Error ? err.message : 'Request failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel">
      <h2>Knowledge Q&amp;A</h2>
      <form onSubmit={onSubmit}>
        <label>
          Question
          <textarea
            minLength={10}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            required
          />
        </label>
        <button type="submit" disabled={busy}>
          Find answer
        </button>
      </form>
      {error ? <p className="notice error">{error}</p> : null}
      {answer ? (
        <div className="output">
          <p>{answer}</p>
          {citations?.map((c) => (
            <details key={c.doc_id} className="citation">
              <summary>{c.doc_id}</summary>
              <p>{c.passage}</p>
            </details>
          ))}
        </div>
      ) : null}
    </section>
  )
}