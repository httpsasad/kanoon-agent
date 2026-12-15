import { useCallback, useEffect, useState } from 'react'
import { remindersApi } from '../api.js'

export function countdownLabel(daysUntil) {
  if (daysUntil <= 0) return 'Aaj hai'
  if (daysUntil === 1) return 'Kal hai'
  return `${daysUntil} din baqi`
}

const REMIND_OPTIONS = [
  { value: 0, label: 'Usi din yaad dilao' },
  { value: 1, label: '1 din pehle' },
  { value: 3, label: '3 din pehle' },
  { value: 7, label: '7 din pehle' },
]

export default function UpcomingHearings() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await remindersApi.upcoming()
      setItems(data.upcoming || [])
    } catch (err) {
      setError(err.message || 'Upcoming hearings load nahi huin')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  async function changePreference(caseId, value) {
    setError('')
    try {
      await remindersApi.setPreference(caseId, Number(value))
      await load()
    } catch (err) {
      setError(err.message || 'Reminder setting save nahi hui')
    }
  }

  async function download(fn) {
    setError('')
    try {
      await fn()
      setNotice('Calendar file download ho gayi — phone/PC calendar mein import kar lein, reminder wahi se aayega.')
    } catch (err) {
      setError(err.message || 'Calendar download nahi hua')
    }
  }

  async function sendDue() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const data = await remindersApi.sendDue()
      setNotice(data.message || 'Done')
    } catch (err) {
      setError(err.message || 'Email reminder nahi gaya')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h2>⏰ Upcoming Hearings</h2>
      <p className="muted">
        Aapke tracked cases ki agli hearing dates, sab se qareeb wali pehle.
        Reminder ka din chunein, phir calendar file download kar ke apne
        phone calendar mein add kar lein — reminder calendar app dega.
      </p>
      <div className="btn-row">
        <button className="btn" onClick={() => download(remindersApi.downloadCalendar)}
          disabled={items.length === 0}>
          📅 Calendar mein add karo (.ics) — saari hearings
        </button>
        <button className="btn secondary" onClick={sendDue} disabled={busy}>
          {busy ? 'Bhej raha hai…' : '✉️ Due reminders email karo'}
        </button>
        <button className="btn ghost" onClick={load}>↻ Refresh</button>
      </div>
      <p className="muted">
        Email sirf tab jata hai jab server par SMTP configure ho; warna
        system saaf bata deta hai ke email configure nahi hai. WhatsApp
        reminder abhi nahi hai — us ke liye paid WhatsApp API chahiye.
      </p>
      {notice && <div className="reminder-banner">{notice}</div>}
      {error && <div className="error">{error}</div>}
      {loading && <p className="muted">Load ho raha hai…</p>}
      {!loading && items.length === 0 && (
        <p className="muted">
          Abhi koi upcoming hearing nahi hai. Pehle Case Search mein koi
          case track karein — jis case ki next hearing date hogi, wo yahan
          nazar aayega.
        </p>
      )}
      {items.map((r) => (
        <div className="clause" key={r.tracked_id}>
          <div className="hearing-row">
            <div>
              <strong>{r.case_number}</strong> — {r.title}
              <div className="muted">
                {r.court} · Status: {r.status}
                {r.is_demo ? ' · DEMO data' : ''}
              </div>
              <div>
                Hearing: <strong>{r.next_hearing_date}</strong>{' '}
                <span className={r.reminder_due ? 'countdown due' : 'countdown'}>
                  {countdownLabel(r.days_until)}
                </span>
                {r.reminder_due && <span className="muted"> · 🔔 Reminder due hai</span>}
              </div>
            </div>
            <div>
              <label className="field">
                <span>Reminder kab mile?</span>
                <select value={r.remind_days_before}
                  onChange={(e) => changePreference(r.case_id, e.target.value)}>
                  {REMIND_OPTIONS.map((o) => (
                    <option key={o.value} value={o.value}>{o.label}</option>
                  ))}
                </select>
              </label>
              <button className="btn secondary"
                onClick={() => download(() => remindersApi.downloadCaseCalendar(r.case_id))}>
                📅 Sirf ye hearing (.ics)
              </button>
            </div>
          </div>
        </div>
      ))}
      <p className="muted">
        Note: free demo server par data restart par reset ho sakta hai —
        is liye .ics calendar file hi asal bharosa hai. Hearing ki date
        official court portal par verify kar lein.
      </p>
    </div>
  )
}
