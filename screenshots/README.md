# Screenshots

Real screenshots of the running KanoonAgent app, captured 2026-12-11 with
headless Chromium via Playwright (local forward proxy so the browser could
reach localhost:5174), logged in as demo@kanoon.pk / Demo1234!. No mockups,
no generated illustrations — all demo data, labelled DEMO in the app.

| File | What it shows |
|---|---|
| `case-search.png` | Case Search homepage, "Ahmed Raza" → 3 results |
| `case-detail.png` | CRL-MISC-4521/2025 detail — Bail Granted, status history, 2 related cases |
| `tracked-cases.png` | "Mere tracked cases" list (2 tracked cases) |
| `document-explainer.png` | Rent Agreement Explainer, Sample B (risky) — Roman Urdu summary, 4 red / 3 amber clauses |
| `draft-letter.png` | Step 3 — generated draft reply letter from the red/amber clauses |

To re-capture: run the app (backend :8000, frontend :5174), log in as the
demo user, and use the Playwright script with the local proxy method
documented in `../PROGRESS.md`.
