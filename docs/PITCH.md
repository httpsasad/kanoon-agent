# KanoonAgent — Pitch (5 slides)

## 1. Problem
Pakistan mein koi bhi shakhs — kirayedar, complainant, accused ka ghar wala —
ye nahi jaan sakta ke uska case kahan khara hai. Case number hai, court hai,
lekin status jan'ne ke liye wakeel, munshi ya court ke chakkar lagane parte
hain. Related cases (same FIR, same party, appeal) ka to pata hi nahi chalta.
Aur Pakistan mein cases ki live status ka **koi single public API nahi hai**.

## 2. Demo (90 seconds — see DEMO_SCRIPT.md)
Search "Ahmed Raza" → uska bail case (Bail Granted), trial case (Pending) aur
appeal (Appeal Filed) ek hi screen par, har ek ki status, last/next hearing
aur related-cases ke reasons ke sath. Phir ek case track karein aur hearing
update add karein — status history live badal jati hai.

## 3. Product
- **Case Search & Tracker:** case number / party / FIR / court / type se
  search, 7 statuses, related cases (Same FIR / Same party / Same law /
  Cited case), tracking + hearing updates.
- **Rent Agreement Explainer (secondary):** photo → Roman Urdu summary →
  risky clauses → draft letter.
- **Honest data layers:** DEMO seed data (labelled), PakLII/court-portal
  link-out directory (no scraping), user-entered tracking (fully real).

## 4. Business model
- Free: case search + 1 tracked case.
- Rs 499/month: unlimited tracking + hearing reminders (SMS/WhatsApp).
- Rs 4,999/month: lawyers/chambers — client cases dashboard, white-label.
- Courts/bar associations: data-partnership (official channel, not scraping).

## 5. Traction & ask
- Traction: **[X] demo cases in the database, [X] users tracking cases,
  [X] hearing updates added** — fill with real numbers only; do not invent.
- Ask: **[X]** — e.g. pilot with [X] lawyers/chambers, and an introduction
  to a court IT cell for official status access.
- Team: full-stack + AI (FastAPI, React, Flutter, ML/CV, GenAI agents).
