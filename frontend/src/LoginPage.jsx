import { useState } from 'react'
import { ApiError } from './http'
import { useAuth } from './auth-context'
import { Icon } from './Icon'

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
const MIN_PASSWORD = 8

const FEATURES = [
  { icon: 'search', title: 'Answers grounded in your files', text: 'Hybrid search and re-ranking find the right passages.' },
  { icon: 'layers', title: 'Every claim is cited', text: 'Click a citation to see the exact source text.' },
  { icon: 'shield', title: 'Private to your account', text: 'Your documents and chats are never shared.' },
]

export function LoginPage() {
  const { signIn, signUp, notice } = useAuth()
  const [mode, setMode] = useState('signin') // 'signin' | 'signup'
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [touched, setTouched] = useState(false)

  const signup = mode === 'signup'
  // Client-side checks give instant feedback; the server checks again.
  const problems = {
    email: EMAIL_RE.test(email.trim()) ? null : 'Enter a valid email address',
    password: signup && password.length < MIN_PASSWORD ? `Use at least ${MIN_PASSWORD} characters` : password ? null : 'Enter your password',
  }

  function switchMode(next) {
    setMode(next)
    setError(null)
    setTouched(false)
  }

  async function submit(e) {
    e.preventDefault()
    setTouched(true)
    if (problems.email || problems.password) return
    setBusy(true)
    setError(null)
    try {
      if (signup) await signUp(email.trim(), password, name.trim() || undefined)
      else await signIn(email.trim(), password)
      // On success the provider flips to "authed" and this page disappears.
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not reach the server. Is the API running?')
      setBusy(false)
    }
  }

  return (
    <div className="auth-page">
      <aside className="auth-hero">
        <div className="brand">
          <span className="brand-mark"><Icon name="logo" size={20} /></span>
          Doc Assistant
        </div>
        <h1>Ask your documents anything.</h1>
        <p className="hero-sub">Upload PDFs, Word files and notes, then chat with them. Answers come with sources.</p>
        <ul className="features">
          {FEATURES.map((f) => (
            <li key={f.title}>
              <span className="feature-icon"><Icon name={f.icon} size={18} /></span>
              <div>
                <strong>{f.title}</strong>
                <span>{f.text}</span>
              </div>
            </li>
          ))}
        </ul>
      </aside>

      <main className="auth-panel">
        <form className="auth-card" onSubmit={submit} noValidate>
          <h2>{signup ? 'Create your account' : 'Welcome back'}</h2>
          <p className="muted">{signup ? 'It takes a few seconds.' : 'Sign in to continue to your documents.'}</p>

          <div className="tabs" role="tablist">
            <button type="button" role="tab" aria-selected={!signup} className={!signup ? 'on' : ''} onClick={() => switchMode('signin')}>Sign in</button>
            <button type="button" role="tab" aria-selected={signup} className={signup ? 'on' : ''} onClick={() => switchMode('signup')}>Create account</button>
          </div>

          {notice && !error && <div className="banner info">{notice}</div>}
          {error && <div className="banner error" role="alert"><Icon name="alert" size={16} />{error}</div>}

          {signup && (
            <label className="field">
              <span>Name <em>(optional)</em></span>
              <input value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" maxLength={80} placeholder="Ada Lovelace" />
            </label>
          )}

          <label className="field">
            <span>Email</span>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              autoFocus
              placeholder="you@example.com"
              aria-invalid={touched && !!problems.email}
            />
            {touched && problems.email && <small className="field-error">{problems.email}</small>}
          </label>

          <label className="field">
            <span>Password</span>
            <div className="password-wrap">
              <input
                type={show ? 'text' : 'password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={signup ? 'new-password' : 'current-password'}
                maxLength={128}
                placeholder={signup ? `At least ${MIN_PASSWORD} characters` : 'Your password'}
                aria-invalid={touched && !!problems.password}
              />
              <button type="button" className="reveal" onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}>
                <Icon name={show ? 'eyeOff' : 'eye'} size={18} />
              </button>
            </div>
            {touched && problems.password && <small className="field-error">{problems.password}</small>}
          </label>

          <button className="btn primary block" disabled={busy}>
            {busy ? <span className="spinner" aria-label="Please wait" /> : signup ? 'Create account' : 'Sign in'}
          </button>

          <p className="switch muted">
            {signup ? 'Already have an account? ' : 'New here? '}
            <button type="button" className="link" onClick={() => switchMode(signup ? 'signin' : 'signup')}>
              {signup ? 'Sign in' : 'Create an account'}
            </button>
          </p>
        </form>
      </main>
    </div>
  )
}
