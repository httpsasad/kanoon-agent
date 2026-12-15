// Fetch wrapper for the KanoonAgent FastAPI backend. No mock data: every
// function below calls the real API. Base URL comes from VITE_API_URL when
// set; otherwise production builds use same origin (the backend serves the
// built frontend, e.g. on Railway) and dev uses http://localhost:8000
// (the Vite dev proxy also forwards /api).
const API_BASE = (import.meta.env.VITE_API_URL
  ?? (import.meta.env.PROD ? '' : 'http://localhost:8000')).replace(/\/$/, '')

export function getToken() {
  return localStorage.getItem('kanoon_token')
}
export function setToken(token) {
  if (token) localStorage.setItem('kanoon_token', token)
  else localStorage.removeItem('kanoon_token')
}
export function getUser() {
  try { return JSON.parse(localStorage.getItem('kanoon_user') || 'null') } catch { return null }
}
export function setUser(user) {
  if (user) localStorage.setItem('kanoon_user', JSON.stringify(user))
  else localStorage.removeItem('kanoon_user')
}
export function logout() {
  setToken(null)
  setUser(null)
}

async function request(path, { method = 'GET', body, auth = false } = {}) {
  const headers = { 'Content-Type': 'application/json' }
  if (auth) {
    const token = getToken()
    if (token) headers.Authorization = `Bearer ${token}`
  }
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  let data = null
  try { data = await res.json() } catch { /* empty / non-JSON body */ }
  if (!res.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail
      : (Array.isArray(detail) ? detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
      : data?.message || `Request failed (${res.status})`)
    const err = new Error(message)
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

async function requestForm(path, formData, { auth = false } = {}) {
  const headers = {}
  if (auth) {
    const token = getToken()
    if (token) headers.Authorization = `Bearer ${token}`
  }
  const res = await fetch(`${API_BASE}${path}`, { method: 'POST', headers, body: formData })
  let data = null
  try { data = await res.json() } catch { /* empty / non-JSON body */ }
  if (!res.ok) {
    const detail = data?.detail
    const message = typeof detail === 'string' ? detail : (data?.message || `Request failed (${res.status})`)
    const err = new Error(message)
    err.status = res.status
    err.data = data
    throw err
  }
  return data
}

export const authApi = {
  login: (email, password) => request('/api/auth/login', { method: 'POST', body: { email, password } }),
}

export const casesApi = {
  statuses: () => request('/api/cases/statuses'),
  sources: () => request('/api/cases/sources'),
  search: (params = {}) => {
    const q = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => { if (v) q.set(k, String(v)) })
    const s = q.toString()
    return request(`/api/cases/search${s ? `?${s}` : ''}`)
  },
  getCase: (id) => request(`/api/cases/${id}`, { auth: true }),
  addCase: (data) => request('/api/cases', { method: 'POST', body: data, auth: true }),
  track: (id, note = '') => request(`/api/cases/${id}/track`, { method: 'POST', body: { note }, auth: true }),
  untrack: (id) => request(`/api/cases/tracked/${id}`, { method: 'DELETE', auth: true }),
  tracked: () => request('/api/cases/tracked', { auth: true }),
  addHearing: (id, data) => request(`/api/cases/${id}/hearing`, { method: 'POST', body: data, auth: true }),
}

export const kanoonApi = {
  samples: () => request('/api/kanoon/samples', { auth: true }),
  documentTypes: () => request('/api/kanoon/document-types', { auth: true }),
  documents: () => request('/api/kanoon/documents', { auth: true }),
  getDocument: (id) => request(`/api/kanoon/documents/${id}`, { auth: true }),
  analyzeText: (title, text) => request('/api/kanoon/analyze-text', {
    method: 'POST', body: { title, text }, auth: true,
  }),
  upload: (file) => {
    const fd = new FormData()
    fd.append('file', file)
    return requestForm('/api/kanoon/upload', fd, { auth: true })
  },
  createDraft: (id, draft) => request(`/api/kanoon/documents/${id}/draft`, {
    method: 'POST', body: draft, auth: true,
  }),
}

async function downloadIcs(path, filename) {
  const token = getToken()
  const res = await fetch(`${API_BASE}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new Error(`Calendar download failed (${res.status})`)
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

export const remindersApi = {
  upcoming: () => request('/api/reminders/upcoming', { auth: true }),
  due: () => request('/api/reminders/due', { auth: true }),
  setPreference: (caseId, remindDaysBefore) => request(`/api/reminders/${caseId}`, {
    method: 'PUT', body: { remind_days_before: remindDaysBefore }, auth: true,
  }),
  sendDue: () => request('/api/reminders/send-due', { method: 'POST', auth: true }),
  downloadCalendar: () => downloadIcs('/api/reminders/calendar.ics', 'kanoon-hearings.ics'),
  downloadCaseCalendar: (caseId) => downloadIcs(
    `/api/reminders/${caseId}/calendar.ics`, `kanoon-hearing-${caseId}.ics`),
}
