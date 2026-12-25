import { AuthProvider } from './AuthProvider'
import { useAuth } from './auth-context'
import { LoginPage } from './LoginPage'
import { Workspace } from './Workspace'

export default function App() {
  return (
    <AuthProvider>
      <Gate />
    </AuthProvider>
  )
}

// Decide what to show: a splash while we check for a saved session, the login page, or the app.
function Gate() {
  const { status, user } = useAuth()
  if (status === 'loading') {
    return (
      <div className="splash">
        <span className="spinner large" aria-label="Loading" />
      </div>
    )
  }
  if (!user) return <LoginPage />
  // key={user.id}: if a different person signs in, React discards all of the previous user's state.
  return <Workspace key={user.id} user={user} />
}
