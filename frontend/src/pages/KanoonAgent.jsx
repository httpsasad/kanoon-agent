import { useEffect, useState } from 'react'
import { kanoonApi } from '../api.js'

const RISK_LABEL = { green: 'Theek hai', amber: 'Check karein', red: 'Khatarnak' }

export default function KanoonAgent() {
  const [samples, setSamples] = useState([])
  const [docs, setDocs] = useState([])
  const [doc, setDoc] = useState(null)
  const [step, setStep] = useState(1)
  const [pasteText, setPasteText] = useState('')
  const [showPaste, setShowPaste] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')

  // Draft form
  const [tenantName, setTenantName] = useState('')
  const [landlordName, setLandlordName] = useState('')
  const [propertyAddress, setPropertyAddress] = useState('')
  const [draftBody, setDraftBody] = useState('')
  const [copied, setCopied] = useState(false)

  async function loadLists() {
    try {
      const [s, d] = await Promise.all([kanoonApi.samples(), kanoonApi.documents()])
      setSamples(s.samples || [])
      setDocs(d || [])
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => { loadLists() }, [])

  function openDoc(data) {
    setDoc(data)
    setStep(2)
    setNotice('')
    setDraftBody('')
    setCopied(false)
  }

  async function openSample(filename, title) {
    setError('')
    setBusy(true)
    try {
      const list = await kanoonApi.documents()
      const found = list.find((d) => d.filename === filename)
      if (found) {
        const full = await kanoonApi.getDocument(found.id)
        openDoc(full)
      } else {
        setError('Sample document seed nahi hua — backend restart karein.')
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleUpload(e) {
    const file = e.target.files?.[0]
    if (!file) return
    setError('')
    setNotice('')
    setBusy(true)
    try {
      const data = await kanoonApi.upload(file)
      if (!data.uploaded) {
        setNotice(`${data.note || 'File read nahi ho saki.'} — neeche paste-text option use karein.`)
        setShowPaste(true)
        return
      }
      openDoc(data)
      await loadLists()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
      e.target.value = ''
    }
  }

  async function handlePaste() {
    setError('')
    setBusy(true)
    try {
      const data = await kanoonApi.analyzeText('Pasted rent agreement', pasteText)
      openDoc(data)
      await loadLists()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function handleDraft() {
    setError('')
    setBusy(true)
    try {
      const data = await kanoonApi.createDraft(doc.id, {
        tenant_name: tenantName || 'Kirayedar',
        landlord_name: landlordName || 'Malik-e-Makan',
        property_address: propertyAddress || 'mentioned property',
        date: new Date().toLocaleDateString('en-GB'),
      })
      setDraftBody(data.body)
      setStep(3)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function copyDraft() {
    navigator.clipboard?.writeText(draftBody).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  function downloadDraft() {
    const blob = new Blob([draftBody], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'kanoonagent-draft-letter.txt'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div className="steps">
        <div className={`step ${step === 1 ? 'active' : ''} ${step > 1 ? 'done' : ''}`}>Step 1 — Document upload karein</div>
        <div className={`step ${step === 2 ? 'active' : ''} ${step > 2 ? 'done' : ''}`}>Step 2 — Roman Urdu summary + risk</div>
        <div className={`step ${step === 3 ? 'active' : ''}`}>Step 3 — Draft letter</div>
      </div>

      {error && <div className="error">{error}</div>}
      {notice && <div className="card"><strong>Note:</strong> {notice}</div>}

      {step === 1 && (
        <div>
          <div className="card">
            <h2>Step 1 — Rent agreement dein</h2>
            <p className="muted">Photo, PDF ya text file upload karein (max 5 MB). Photo ke liye OCR sirf tab kaam karega jab Tesseract installed ho — warna paste-text option use karein.</p>
            <label className="btn">
              📎 File upload karein
              <input type="file" accept=".txt,.pdf,.png,.jpg,.jpeg,.webp" onChange={handleUpload} style={{ display: 'none' }} disabled={busy} />
            </label>
            <div className="btn-row">
              <button className="btn secondary" onClick={() => setShowPaste(!showPaste)} disabled={busy}>
                {showPaste ? 'Paste box band karein' : '✍️ Text paste karein'}
              </button>
            </div>
            {showPaste && (
              <div>
                <label className="field">
                  <span>Agreement ka text yahan paste karein</span>
                  <textarea value={pasteText} onChange={(e) => setPasteText(e.target.value)} placeholder="RENT AGREEMENT&#10;1. Monthly Rent: ..." />
                </label>
                <button className="btn" onClick={handlePaste} disabled={busy || pasteText.trim().length < 50}>
                  {busy ? 'Analysing…' : 'Analyse karein'}
                </button>
              </div>
            )}
          </div>

          <div className="card">
            <h2>Demo samples — ek click par dekhein</h2>
            <p className="muted">Ye 3 demo agreements hain (kisi asli shakhs ke documents nahi).</p>
            <div className="sample-grid">
              {samples.map((s) => (
                <button key={s.filename} className="sample" onClick={() => openSample(s.filename, s.title)} disabled={busy}>
                  <strong>{s.title}</strong>
                  <p className="muted">{s.description}</p>
                </button>
              ))}
            </div>
          </div>

          {docs.length > 0 && (
            <div className="card">
              <h2>Mere documents</h2>
              {docs.map((d) => (
                <div key={d.id} style={{ display: 'flex', justifyContent: 'space-between', gap: 8, padding: '6px 0', borderBottom: '1px solid #eee' }}>
                  <span>{d.title} <span className={`risk ${d.overall_risk}`}>{RISK_LABEL[d.overall_risk] || d.overall_risk}</span></span>
                  <button className="btn ghost" onClick={async () => { const full = await kanoonApi.getDocument(d.id); openDoc(full) }}>Kholain</button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {step >= 2 && doc && (
        <div>
          <div className="card">
            <h2>{doc.title}</h2>
            <p>
              <span className={`risk ${doc.overall_risk}`}>{RISK_LABEL[doc.overall_risk] || doc.overall_risk}</span>
              {' '} {doc.red_count} red · {doc.amber_count} amber · {doc.clauses?.length || 0} shartein
              {' '} · OCR: {doc.ocr_mode} · Mode: {doc.generation_mode}
            </p>
            <h3>Khulasa (Roman Urdu)</h3>
            <p>{doc.summary_roman_urdu}</p>
            {doc.ocr_note && <p className="muted">OCR note: {doc.ocr_note}</p>}
            <div className="btn-row">
              <button className="btn secondary" onClick={() => { setStep(1); setDoc(null) }}>← Naya document</button>
            </div>
          </div>

          <div className="card">
            <h2>Shartein — ek ek karke</h2>
            {(doc.clauses || []).map((c) => (
              <div key={c.id || c.number} className={`clause ${c.risk}`}>
                <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, flexWrap: 'wrap' }}>
                  <strong>Shart {c.number} — {c.category_label}</strong>
                  <span className={`risk ${c.risk}`}>{RISK_LABEL[c.risk] || c.risk}</span>
                </div>
                <p className="clause-text">{c.text}</p>
                <p><strong>Matlab:</strong> {c.explanation_roman_urdu}</p>
                <p><strong>Risk kyun:</strong> {c.risk_reason_roman_urdu}</p>
                <p className="muted">{c.risk_reason_en}</p>
              </div>
            ))}
          </div>

          <div className="card">
            <h2>Extracted text</h2>
            <pre className="extract">{doc.original_text}</pre>
          </div>

          <div className="card">
            <h2>Step 3 — Draft reply letter banayein</h2>
            <p className="muted">Ye draft un sharton par based hai jo red ya amber hain. Edit kar sakte hain — ye sirf draft hai.</p>
            <label className="field"><span>Aapka naam (Kirayedar)</span>
              <input value={tenantName} onChange={(e) => setTenantName(e.target.value)} placeholder="e.g. Bilal Hussain" />
            </label>
            <label className="field"><span>Malik-e-Makan ka naam</span>
              <input value={landlordName} onChange={(e) => setLandlordName(e.target.value)} placeholder="e.g. Ahmed Raza" />
            </label>
            <label className="field"><span>Property ka pata</span>
              <input value={propertyAddress} onChange={(e) => setPropertyAddress(e.target.value)} placeholder="e.g. House 12, Gulberg III, Lahore" />
            </label>
            <div className="btn-row">
              <button className="btn" onClick={handleDraft} disabled={busy}>{busy ? 'Ban raha hai…' : '📝 Draft letter banayein'}</button>
            </div>
          </div>
        </div>
      )}

      {step === 3 && draftBody && (
        <div className="card">
          <h2>Draft letter — edit kar sakte hain</h2>
          <textarea value={draftBody} onChange={(e) => setDraftBody(e.target.value)} style={{ minHeight: 320 }} />
          <div className="btn-row">
            <button className="btn" onClick={copyDraft}>{copied ? 'Copied ✓' : '📋 Copy karein'}</button>
            <button className="btn secondary" onClick={downloadDraft}>⬇️ Download (.txt)</button>
            <button className="btn ghost" onClick={() => setStep(2)}>← Wapas sharton par</button>
          </div>
          <p className="muted">Yaad rakhein: ye draft demo hai, legal advice nahi. Bhejne se pehle lawyer se check karwa lein.</p>
        </div>
      )}
    </div>
  )
}
