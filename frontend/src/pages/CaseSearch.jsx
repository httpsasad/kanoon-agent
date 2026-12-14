import { useEffect, useState } from 'react'
import { casesApi } from '../api.js'

const STATUS_CLASS = {
  'Pending': 'amber',
  'Bail Granted': 'green',
  'Bail Rejected': 'red',
  'Convicted-Sentenced': 'red',
  'Acquitted': 'green',
  'Dismissed': 'amber',
  'Appeal Filed': 'amber',
}

export default function CaseSearch() {
  const [q, setQ] = useState('')
  const [court, setCourt] = useState('')
  const [caseType, setCaseType] = useState('')
  const [status, setStatus] = useState('')
  const [meta, setMeta] = useState({ statuses: [], courts: [], case_types: [] })
  const [sources, setSources] = useState([])
  const [results, setResults] = useState([])
  const [counts, setCounts] = useState({})
  const [selected, setSelected] = useState(null)
  const [tracked, setTracked] = useState([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [showAdd, setShowAdd] = useState(false)
  const [showHearing, setShowHearing] = useState(false)
  const [hearing, setHearing] = useState({ event_date: '', status: 'Pending', note: '' })
  const [newCase, setNewCase] = useState({
    case_number: '', title: '', court: 'Lahore High Court', case_type: 'Criminal',
    fir_number: '', petitioner: '', respondent: '', section_law: '',
    status: 'Pending', status_detail: '', summary: '',
  })

  async function runSearch(params = {}) {
    setError('')
    setBusy(true)
    try {
      const data = await casesApi.search({ q, court, case_type: caseType, status, ...params })
      setResults(data.results || [])
      setCounts(data.status_counts || {})
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    casesApi.statuses().then(setMeta).catch((e) => setError(e.message))
    casesApi.sources().then((d) => setSources(d.sources || [])).catch(() => {})
    casesApi.tracked().then((d) => setTracked(d.tracked || [])).catch(() => {})
    runSearch()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  async function openCase(id) {
    setError('')
    try {
      const data = await casesApi.getCase(id)
      setSelected(data)
    } catch (err) {
      setError(err.message)
    }
  }

  async function toggleTrack(id, isTracked) {
    try {
      if (isTracked) await casesApi.untrack(id)
      else await casesApi.track(id)
      const t = await casesApi.tracked()
      setTracked(t.tracked || [])
      if (selected?.id === id) await openCase(id)
    } catch (err) {
      setError(err.message)
    }
  }

  async function submitHearing() {
    try {
      const data = await casesApi.addHearing(selected.id, hearing)
      setSelected(data)
      setShowHearing(false)
      await runSearch()
    } catch (err) {
      setError(err.message)
    }
  }

  async function submitNewCase() {
    try {
      const data = await casesApi.addCase(newCase)
      setShowAdd(false)
      setSelected(data)
      await runSearch()
    } catch (err) {
      setError(err.message)
    }
  }

  const trackedIds = new Set(tracked.map((t) => t.id))

  return (
    <div>
      <div className="disclaimer">
        ⚠️ <strong>Demo data only.</strong> Case status must be verified on the official court portal
        or with a lawyer. This is not legal advice.
      </div>

      <div className="card">
        <h2>🔍 Apna case dhoondein</h2>
        <p className="muted">Case number, party ka naam, FIR number, court ya case type se search karein — phir us case se judi saari cases aur unki status dekhein.</p>
        <form onSubmit={(e) => { e.preventDefault(); runSearch() }}>
          <label className="field">
            <span>Search — case number / party / FIR / section</span>
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. CRL-MISC-4521/2025, Ahmed Raza, FIR 123/2025, PPC 302" />
          </label>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <label className="field" style={{ flex: 1, minWidth: 160 }}>
              <span>Court</span>
              <select value={court} onChange={(e) => setCourt(e.target.value)}>
                <option value="">All courts</option>
                {(meta.courts || []).map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </label>
            <label className="field" style={{ flex: 1, minWidth: 140 }}>
              <span>Case type</span>
              <select value={caseType} onChange={(e) => setCaseType(e.target.value)}>
                <option value="">All types</option>
                {(meta.case_types || []).map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </label>
            <label className="field" style={{ flex: 1, minWidth: 160 }}>
              <span>Status</span>
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">All statuses</option>
                {(meta.statuses || []).map((s) => <option key={s} value={s}>{s}</option>)}
              </select>
            </label>
          </div>
          <div className="btn-row">
            <button className="btn" type="submit" disabled={busy}>{busy ? 'Searching…' : 'Search karein'}</button>
            <button className="btn secondary" type="button" onClick={() => { setQ(''); setCourt(''); setCaseType(''); setStatus(''); runSearch({ q: '', court: '', case_type: '', status: '' }) }}>Clear</button>
            <button className="btn ghost" type="button" onClick={() => setShowAdd(!showAdd)}>+ Apna case add karein</button>
          </div>
        </form>
        {Object.keys(counts).length > 0 && (
          <p className="muted">
            {Object.entries(counts).map(([s, n]) => `${s}: ${n}`).join(' · ')}
          </p>
        )}
      </div>

      {error && <div className="error">{error}</div>}

      {showAdd && (
        <div className="card">
          <h2>Apna case add karein</h2>
          <p className="muted">Ye case sirf aapke account mein save hoga — ye user-entered data hai, official record nahi.</p>
          <label className="field"><span>Case number *</span><input value={newCase.case_number} onChange={(e) => setNewCase({ ...newCase, case_number: e.target.value })} placeholder="e.g. CRL-MISC-999/2026" /></label>
          <label className="field"><span>Title *</span><input value={newCase.title} onChange={(e) => setNewCase({ ...newCase, title: e.target.value })} placeholder="e.g. Ali Khan v State" /></label>
          <label className="field"><span>Court</span>
            <select value={newCase.court} onChange={(e) => setNewCase({ ...newCase, court: e.target.value })}>
              {(meta.courts || []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label className="field"><span>Case type</span>
            <select value={newCase.case_type} onChange={(e) => setNewCase({ ...newCase, case_type: e.target.value })}>
              {(meta.case_types || []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label className="field"><span>FIR number</span><input value={newCase.fir_number} onChange={(e) => setNewCase({ ...newCase, fir_number: e.target.value })} placeholder="e.g. FIR 45/2026" /></label>
          <label className="field"><span>Petitioner</span><input value={newCase.petitioner} onChange={(e) => setNewCase({ ...newCase, petitioner: e.target.value })} /></label>
          <label className="field"><span>Respondent</span><input value={newCase.respondent} onChange={(e) => setNewCase({ ...newCase, respondent: e.target.value })} /></label>
          <label className="field"><span>Section / Law</span><input value={newCase.section_law} onChange={(e) => setNewCase({ ...newCase, section_law: e.target.value })} placeholder="e.g. PPC 420" /></label>
          <label className="field"><span>Status</span>
            <select value={newCase.status} onChange={(e) => setNewCase({ ...newCase, status: e.target.value })}>
              {(meta.statuses || []).map((s) => <option key={s} value={s}>{s}</option>)}
            </select>
          </label>
          <label className="field"><span>Summary</span><textarea value={newCase.summary} onChange={(e) => setNewCase({ ...newCase, summary: e.target.value })} /></label>
          <div className="btn-row">
            <button className="btn" onClick={submitNewCase} disabled={!newCase.case_number || !newCase.title}>Save karein</button>
          </div>
        </div>
      )}

      <div className="card">
        <h2>Results ({results.length})</h2>
        {results.length === 0 && <p className="muted">Koi case nahi mila — search ya filter badal kar dekhein.</p>}
        {results.map((r) => (
          <div key={r.id} className="clause" style={{ borderLeftColor: '#7c3aed' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
              <strong>{r.case_number} — {r.title}</strong>
              <span className={`risk ${STATUS_CLASS[r.status] || 'amber'}`}>{r.status}</span>
            </div>
            <p className="muted">{r.court} · {r.case_type}{r.fir_number ? ` · ${r.fir_number}` : ''}{r.section_law ? ` · ${r.section_law}` : ''}</p>
            <p>{r.summary}</p>
            <p className="muted">Last hearing: {r.last_hearing_date || '—'} · Next hearing: {r.next_hearing_date || '—'}{r.is_demo ? ' · DEMO data' : ' · User-entered'}</p>
            <div className="btn-row">
              <button className="btn" onClick={() => openCase(r.id)}>Detail + related cases dekhein</button>
              <button className="btn secondary" onClick={() => toggleTrack(r.id, trackedIds.has(r.id))}>
                {trackedIds.has(r.id) ? '✓ Tracked — untrack' : '🔔 Track karein'}
              </button>
            </div>
          </div>
        ))}
      </div>

      {selected && (
        <div className="card">
          <h2>{selected.case_number} — {selected.title}</h2>
          <p><span className={`risk ${STATUS_CLASS[selected.status] || 'amber'}`}>{selected.status}</span> {selected.status_detail}</p>
          <p className="muted">{selected.court} · {selected.case_type} · {selected.section_law} · Judge: {selected.judge || '—'}</p>
          <p>{selected.summary}</p>
          <p className="muted">Filed: {selected.filing_date || '—'} · Last hearing: {selected.last_hearing_date || '—'} · Next hearing: {selected.next_hearing_date || '—'} · Source: {selected.source}{selected.is_demo ? ' (DEMO)' : ''}</p>
          <div className="btn-row">
            <button className="btn secondary" onClick={() => toggleTrack(selected.id, selected.tracked_by_you)}>
              {selected.tracked_by_you ? '✓ Tracked — untrack' : '🔔 Track karein'}
            </button>
            <button className="btn ghost" onClick={() => setShowHearing(!showHearing)}>+ Hearing update add karein</button>
          </div>
          {showHearing && (
            <div>
              <label className="field"><span>Hearing date</span><input type="date" value={hearing.event_date} onChange={(e) => setHearing({ ...hearing, event_date: e.target.value })} /></label>
              <label className="field"><span>New status</span>
                <select value={hearing.status} onChange={(e) => setHearing({ ...hearing, status: e.target.value })}>
                  {(meta.statuses || []).map((s) => <option key={s} value={s}>{s}</option>)}
                </select>
              </label>
              <label className="field"><span>Note</span><textarea value={hearing.note} onChange={(e) => setHearing({ ...hearing, note: e.target.value })} /></label>
              <button className="btn" onClick={submitHearing} disabled={!hearing.event_date}>Save update</button>
            </div>
          )}

          <h3>Status history</h3>
          {(selected.events || []).map((ev) => (
            <p key={ev.id}>📅 {ev.event_date} — <strong>{ev.status}</strong> · {ev.note}</p>
          ))}

          <h3>Related cases ({(selected.related || []).length})</h3>
          <p className="muted">Same FIR, same party, same law ya cited cases — har ek ki apni status ke sath.</p>
          {(selected.related || []).map(({ case: rc, reason }) => (
            <div key={rc.id} className="clause" style={{ borderLeftColor: '#7c3aed' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                <strong>{rc.case_number} — {rc.title}</strong>
                <span className={`risk ${STATUS_CLASS[rc.status] || 'amber'}`}>{rc.status}</span>
              </div>
              <p className="muted">Related kyun: {reason} · {rc.court} · Next hearing: {rc.next_hearing_date || '—'}</p>
              <button className="btn ghost" onClick={() => openCase(rc.id)}>Is case ko kholain</button>
            </div>
          ))}
          {(selected.related || []).length === 0 && <p className="muted">Is case se judi koi aur case database mein nahi hai.</p>}
        </div>
      )}

      {tracked.length > 0 && (
        <div className="card">
          <h2>🔔 Mere tracked cases ({tracked.length})</h2>
          {tracked.map((t) => (
            <p key={t.id}>{t.case_number} — {t.title} · <span className={`risk ${STATUS_CLASS[t.status] || 'amber'}`}>{t.status}</span></p>
          ))}
        </div>
      )}

      <div className="card">
        <h2>📚 Kahan se verify karein? (Sources directory)</h2>
        <p className="muted">Pakistan mein cases ki live status ka koi single public API nahi hai. Neeche woh jagah hain jahan asli data hai — KanoonAgent in sites ko scrape nahi karta, sirf link deta hai.</p>
        {sources.map((s) => (
          <div key={s.id} style={{ marginBottom: 12 }}>
            <strong><a href={s.url} target="_blank" rel="noreferrer">{s.name}</a></strong>
            <span className="muted"> — {s.layer}</span>
            <p className="muted">{s.what_it_publishes}<br />{s.how_to_use}<br /><em>{s.live_integration}</em></p>
          </div>
        ))}
      </div>
    </div>
  )
}
