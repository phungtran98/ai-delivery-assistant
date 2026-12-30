import { AuthProvider, useAuth } from './auth/AuthContext'
import { AppShell } from './layout/AppShell'
import { LoginPage } from './pages/LoginPage'

function Root() {
  const { session } = useAuth()
  return session ? <AppShell /> : <LoginPage />
}

export default function App() {
  return (
    <AuthProvider>
      <Root />
    </AuthProvider>
  )
}