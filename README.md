# ⚖️ KanoonAgent — Case Search & Tracker for Pakistan

**Apna case dhoondein — related cases aur unki status ke sath.**

🚀 **Live demo:** https://kanoon-agent.onrender.com
(free instance — pehli request par jagney mein ~1 minute lag sakta hai)

Any person in Pakistan enters their case (case number, court, party name,
FIR number, case type) and sees that case's details and current status, plus
ALL related cases — same FIR, same party, same law, cited cases — each with
its status: Pending / Bail Granted / Bail Rejected / Convicted-Sentenced /
Acquitted / Dismissed / Appeal Filed, and last/next hearing dates.

> ⚠️ **Demo data only.** Case status must be verified on the official court
> portal / with a lawyer. This is not legal advice.

## Why this exists

Pakistan mein cases ki live status ka **koi single public API nahi hai**.
KanoonAgent is sach ko chhupata nahi — wo 4 layers mein kaam karta hai:

| Layer | Kya hai | Status |
|---|---|---|
| **A — Seeded demo data** | 13 demo cases (invented parties, clearly labelled DEMO) covering all 7 statuses, so search / related cases / filters end-to-end kaam karte hain | ✅ Working in MVP |
| **B — Public case-law** | PakLII / Supreme Court / High Court judgments — search by citation, party, provision | 🔗 Link-out directory (no scraping) |
| **C — Court status portals** | LHC, SHC, IHC, PHC, Supreme Court — "check live on the court's own portal" with links | 🔗 Link-out directory |
| **D — User tracking** | Apna case save/track karein, hearing-date updates manually add karein, status history | ✅ Working in MVP |

## Features

### 🔍 Case Search & Tracker (core)
- Search by case number, party name, FIR number, section/law, court, case type
- Filters by status (all 7), court, case type
- Case detail: status, status detail, filing / last hearing / next hearing dates, judge, summary
- **Related cases** with reasons: Same FIR · Same party · Same law/section · Cited case
- Status history timeline (hearing events)
- **Track** any case; add your own hearing updates (status changes with them)
- **Add your own case** (user-entered, labelled as such — not official data)
- Sources directory: PakLII, Supreme Court, LHC, SHC, IHC, PHC

### 📄 Rent Agreement Explainer (secondary feature)
- Upload a rent agreement photo / PDF / text file (max 5 MB) or paste the text
- Roman Urdu summary, clause-by-clause explanation
- Risky clauses flagged green / amber / red with plain-language reasons
- Draft reply letter (editable, copy / download)
- OCR: `.txt` read directly, `.pdf` via `pdftotext`, photos via Tesseract
  **only if installed** — otherwise an honest `ocr_mode: "unavailable"` and
  the paste-text path. An OCR result is never faked.
- Analysis is **rule-based** (`generation_mode: "rule-based-demo"`) — no live
  LLM call, no law citations invented.

## Tech stack

- **Backend:** FastAPI (Python), SQLAlchemy + SQLite, JWT auth
- **Frontend:** React 18 + Vite (port 5174)
- **Agents:** hand-rolled, auditable state machine — Reader → Explainer →
  Risk → Drafter (document side); search/related-cases are deterministic
  rules over the case database (no black box)

## Run it

```bash
cd kanoon-agent
python3 -m venv venv && source venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --reload --port 8000   # http://localhost:8000/docs
cd frontend && npm install && npm run dev       # http://localhost:5174
```

Demo login: **demo@kanoon.pk / Demo1234!**

Or with Docker Compose (backend only):

```bash
docker compose up --build
```

## Tests

```bash
python -m pytest backend/tests -v
```

**56 tests pass** (28 document-explainer + 19 case-tracker + 9 hearing
reminders). No network, no LLM, no scraping involved.

## API (main endpoints)

| Endpoint | What it does |
|---|---|
| `GET /api/cases/search?q=&court=&case_type=&status=` | Search cases + status counts |
| `GET /api/cases/{id}` | Case detail + related cases + events |
| `POST /api/cases` | Add your own case (auth) |
| `POST /api/cases/{id}/track` | Track a case (auth) |
| `GET /api/cases/tracked` | My tracked cases (auth) |
| `POST /api/cases/{id}/hearing` | Add a hearing/status update (auth) |
| `GET /api/cases/sources` | Public-sources directory (link-out only) |
| `GET /api/cases/statuses` | Statuses, courts, case types |
| `POST /api/kanoon/upload` | Upload a rent agreement (max 5 MB) |
| `POST /api/kanoon/analyze-text` | Analyse pasted agreement text |
| `POST /api/kanoon/documents/{id}/draft` | Generate the draft reply letter |
| `GET /api/reminders/upcoming` | Tracked hearings, soonest first (auth) |
| `GET /api/reminders/due` | Reminders due today (auth) |
| `PUT /api/reminders/{case_id}` | Set remind-days-before: 0/1/3/7 (auth) |
| `GET /api/reminders/calendar.ics` | Calendar file, all tracked hearings (auth) |
| `POST /api/reminders/send-due` | Email due reminders, only if SMTP set (auth) |

## ⏰ Hearing Reminders

Track a case and choose when to be reminded — **same day, 1, 3 or 7 days
before** the next hearing date. The **Upcoming Hearings** tab lists tracked
hearings soonest-first with a countdown ("Aaj hai", "Kal hai", "3 din
baqi"), and a banner appears in the app when a reminder is due.

- **Calendar (.ics):** download `kanoon-hearings.ics` (all tracked
  hearings, or one case at a time) and import it into your phone/PC
  calendar. Each event carries an alarm matching your remind-days
  preference, so your calendar app does the reminding — no server needed.
- **Email (optional):** set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
  `SMTP_PASSWORD` and `SMTP_FROM` in the environment (see `.env.example`),
  then "Due reminders email karo" sends one summary email of reminders due
  today. If SMTP is not configured, nothing is sent and the API/UI says so
  plainly — sends are never faked.
- **Honest limits:** on the free Render demo the SQLite database is
  ephemeral, so tracked cases and reminder preferences reset when the
  service restarts — the downloaded .ics file is the reliable copy.
  WhatsApp/SMS reminders are **not** included: they need a paid
  WhatsApp Business / SMS API. Hearing dates must still be verified on
  the official court portal.

## Screenshots

Real screenshots of the running app (demo data only). Captured 2026-12-11 with
headless Chromium via Playwright, logged in as the demo user.

### Case Search — "Ahmed Raza" returns 3 related cases
![Case search — Ahmed Raza, 3 results](screenshots/case-search.png)

### Case detail — CRL-MISC-4521/2025, Bail Granted, with related cases + status history
![Case detail — Bail Granted, related cases, status history](screenshots/case-detail.png)

### Tracked cases — "Mere tracked cases" list
![Tracked cases](screenshots/tracked-cases.png)

### Rent Agreement Explainer — Sample B (risky), Roman Urdu summary + red/amber risk flags
![Document explainer — risky rent agreement, Roman Urdu summary, risk flags](screenshots/document-explainer.png)

### Draft reply letter — Step 3, generated from the red/amber clauses
![Draft reply letter](screenshots/draft-letter.png)

## Project structure

```
kanoon-agent/
├── backend/            FastAPI app (main.py, cases.py, kanoon.py, sources.py, ocr.py)
│   ├── routers/        auth, cases, kanoon
│   └── tests/          47 tests
├── frontend/           React + Vite (CaseSearch is the homepage)
├── data/samples/       3 demo rent agreements (.txt)
├── docs/               pitch + demo script
└── screenshots/        real app screenshots
```

## Roadmap

- [ ] Real court-portal status checks (per-court, with the court's permission / official channel)
- [ ] PakLII citation search integration (link-out → in-app results)
- [ ] FIR, nikah nama, court notice document types in the explainer
- [ ] Flutter mobile app (photo → case search on the phone)
- [ ] SMS/WhatsApp hearing-date reminders for tracked cases

## Disclaimer

KanoonAgent is a **demo**. Seeded cases are invented demo data. Case status
must always be verified on the official court portal or with a licensed
lawyer. Nothing here is legal advice.
