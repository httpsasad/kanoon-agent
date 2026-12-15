import { useEffect, useState } from 'react'
import { authApi, getUser, logout, remindersApi, setToken, setUser } from './api.js'
import CaseSearch from './pages/CaseSearch.jsx'
import KanoonAgent from './pages/KanoonAgent.jsx'
import UpcomingHearings, { countdownLabel } from './pages/UpcomingHearings.jsx'

export default function App() {
  const [user, setUserState] = useState(() => getUser())
  const [tab, setTab] = useState('cases')
  const [email, setEmail] = useState('demo@kanoon.pk')
  const [password, setPassword] = useState('Demo1234!')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [dueReminders, setDueReminders] = useState([])

  useEffect(() => {
    if (!user) { setDueReminders([]); return }
    remindersApi.due()
      .then((d) => setDueReminders(d.due || []))
      .catch(() => setDueReminders([]))
  }, [user, tab])

  async function doLogin(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const data = await authApi.login(email, password)
      setToken(data.access_token)
      setUser(data.user)
      setUserState(data.user)
    } catch (err) {
      setError(err.message || 'Login failed')
    } finally {
      setBusy(false)
    }
  }

  function doLogout() {
    logout()
    setUserState(null)
  }

  if (!user) {
    return (
      <div className="app">
        <div className="card login">
          <h1>⚖️ KanoonAgent</h1>
          <p className="muted">Rent agreement samjhein — Roman Urdu mein. Demo only, not legal advice.</p>
          <form onSubmit={doLogin}>
            <label className="field">
              <span>Email</span>
              <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required />
            </label>
            <label className="field">
              <span>Password</span>
              <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" required />
            </label>
            {error && <div className="error">{error}</div>}
            <div className="btn-row">
              <button className="btn" type="submit" disabled={busy}>{busy ? 'Logging in…' : 'Login'}</button>
            </div>
          </form>
          <p className="muted">Demo login: demo@kanoon.pk / Demo1234!</p>
          <p className="muted">MVP covers rent agreements only. FIR, nikah nama and court notices are coming later.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>⚖️ KanoonAgent</h1>
          <p>Case search & tracker — apna case dhoondein, related cases aur status dekhein</p>
        </div>
        <div>
          <span className="muted">{user.name} ({user.email})</span>
          {' '}
          <button className="btn ghost" onClick={doLogout}>Logout</button>
        </div>
      </header>
      <div className="disclaimer">
        ⚠️ <strong>Demo data only.</strong> Case status must be verified on the official court portal
        or with a lawyer. This is not legal advice.
      </div>
      <div className="btn-row" style={{ marginBottom: 8 }}>
        <button className={tab === 'cases' ? 'btn' : 'btn secondary'} onClick={() => setTab('cases')}>🔍 Case Search & Tracker</button>
        <button className={tab === 'hearings' ? 'btn' : 'btn secondary'} onClick={() => setTab('hearings')}>⏰ Upcoming Hearings</button>
        <button className={tab === 'docs' ? 'btn' : 'btn secondary'} onClick={() => setTab('docs')}>📄 Rent Agreement Explainer</button>
      </div>
      {dueReminders.length > 0 && (
        <div className="reminder-banner">
          🔔 <strong>Hearing reminder:</strong>{' '}
          {dueReminders.map((r) => (
            `${r.case_number} (${r.court}) — hearing ${r.next_hearing_date}, ${countdownLabel(r.days_until).toLowerCase()}`
          )).join(' · ')}
          {' '}
          <button className="btn secondary" onClick={() => setTab('hearings')}>
            Upcoming Hearings dekhein
          </button>
        </div>
      )}
      {tab === 'cases' ? <CaseSearch />
        : tab === 'hearings' ? <UpcomingHearings />
        : <KanoonAgent />}
      <p className="footer">
        KanoonAgent — case search over DEMO data + rule-based document explainer.
        No live court API exists; verify status on the official portal.
      </p>
    </div>
  )
}
