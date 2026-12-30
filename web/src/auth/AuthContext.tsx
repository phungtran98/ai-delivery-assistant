import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { api, signIn, type Session } from '../api/client'

type AuthContextValue = {
  session: Session | null
  login: (username: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null)

  const login = useCallback(async (username: string, password: string) => {
    const next = await signIn(username, password)
    await api('/session', next.access_token)
    setSession(next)
  }, [])

  const logout = useCallback(() => setSession(null), [])

  const value = useMemo(() => ({ session, login, logout }), [session, login, logout])
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('AuthProvider missing')
  return ctx
}
