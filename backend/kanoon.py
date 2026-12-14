"""KanoonAgent — pure, deterministic logic for the rent-agreement MVP.

Honest-by-design, in the same spirit as DukaanAgent:

* OCR: real text extraction only. ``.txt`` files are read directly,
  ``.pdf`` files are read with the system ``pdftotext`` tool, and photos
  use Tesseract *only if it is installed*. If no OCR engine is available
  for a photo, the result is ``ocr_mode="unavailable"`` with empty text —
  an OCR result is NEVER faked. The frontend always offers a paste-text
  path, so the demo works without OCR.
* Explanation / risk / drafting is RULE-BASED (keyword + number rules
  over the extracted clauses). There is NO live LLM call here — no
  GEMINI/OPENAI key exists in this environment. Every API response
  carries ``generation_mode: "rule-based-demo"``.
* No law citations are invented. The code never emits a section number,
  case name or statute reference. Risk reasons point only to the clause
  itself and to a generic pointer: "check the relevant provincial Rent
  Act with a licensed lawyer". Every UI page carries the disclaimer:
  "This is a demo, not legal advice. Consult a licensed lawyer."

Agent pipeline (hand-rolled, auditable state machine, one function per
agent — no black box):
  1. Reader Agent   — extract text + split into clauses.
  2. Explainer Agent — Roman Urdu summary per clause + whole document.
  3. Risk Agent     — green / amber / red per clause, with a reason.
  4. Drafter Agent  — reply-letter template from the flagged clauses.
"""

import re

GENERATION_MODE = "rule-based-demo"
DISCLAIMER = "This is a demo, not legal advice. Consult a licensed lawyer."

# ---------------------------------------------------------------------------
# Document-type detection
# ---------------------------------------------------------------------------

RENT_KEYWORDS = [
    "rent", "kiraya", "landlord", "makaan malik", "tenant", "kirayedar",
    "security deposit", "advance", "eviction", "rent agreement",
    "kiraya nama", "property", "monthly rent", "house rent",
]

DOC_TYPE_KEYWORDS = {
    "rent_agreement": RENT_KEYWORDS,
}


def detect_document_type(text: str) -> str:
    """Return 'rent_agreement' when the text looks like one, else 'unknown'."""
    low = text.lower()
    hits = sum(1 for kw in RENT_KEYWORDS if kw in low)
    if hits >= 3:
        return "rent_agreement"
    return "unknown"


# ---------------------------------------------------------------------------
# Number extraction (Rs amounts, months, days, percentages)
# ---------------------------------------------------------------------------

_RS_RE = re.compile(r"(?:rs\.?|pkr)\s*([\d,]+(?:\.\d+)?)", re.IGNORECASE)
_MONTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*months?", re.IGNORECASE)
_DAY_RE = re.compile(r"(\d+(?:\.\d+)?)\s*days?", re.IGNORECASE)
_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%", re.IGNORECASE)
_YEAR_RE = re.compile(r"(\d+(?:\.\d+)?)\s*years?", re.IGNORECASE)


def _num(m):
    try:
        return float(m.group(1).replace(",", ""))
    except Exception:
        return None


def extract_numbers(text: str) -> dict:
    """Pull the numbers a risk rule needs out of a clause."""
    out = {"amounts_rs": [], "months": [], "days": [], "percent": [], "years": []}
    for m in _RS_RE.finditer(text):
        v = _num(m)
        if v is not None:
            out["amounts_rs"].append(v)
    for pat, key in ((_MONTH_RE, "months"), (_DAY_RE, "days"),
                     (_PCT_RE, "percent"), (_YEAR_RE, "years")):
        for m in pat.finditer(text):
            v = _num(m)
            if v is not None:
                out[key].append(v)
    return out


# ---------------------------------------------------------------------------
# Clause splitting — Reader Agent
# ---------------------------------------------------------------------------

_NUMBERED_RE = re.compile(r"^\s*(\d+)[\.\)]\s+(.*\S)\s*$")
_CLAUSE_HEADING_RE = re.compile(
    r"^\s*(?:clause|shiq|shart)\s*(\d+)\s*[:\.\)\-]?\s*(.*\S)\s*$", re.IGNORECASE)


def split_clauses(text: str) -> list:
    """Split agreement text into clauses.

    Numbered lines ("1. Rent: ...") start a new clause; following lines
    are appended to the current clause. Unnumbered text before the first
    number becomes clause 0 (preamble). Blank lines are ignored.
    """
    clauses = []
    current = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = _NUMBERED_RE.match(line) or _CLAUSE_HEADING_RE.match(line)
        if m:
            if current is not None:
                clauses.append(current)
            current = {"number": int(m.group(1)), "text": m.group(2).strip()}
        elif current is not None:
            current["text"] += " " + line
        else:
            current = {"number": 0, "text": line}
    if current is not None:
        clauses.append(current)
    # Renumber sequentially (preamble keeps 0, then 1..n in order).
    numbered = [c for c in clauses if c["number"] != 0]
    for i, c in enumerate(numbered, start=1):
        c["number"] = i
    return clauses


# ---------------------------------------------------------------------------
# Clause classification — part of the Reader Agent
# ---------------------------------------------------------------------------

# (category, keywords, roman urdu label)
CATEGORY_RULES = [
    ("rent", ["monthly rent", "rent is", "rent of rs", "kiraya", "rent shall",
              "rent amount", "rent per month"],
     "Kiraya (Rent)"),
    ("security_deposit", ["security deposit", "security amount", "advance",
                          "advance payment", "refundable deposit", "zamanat",
                          "security money"],
     "Advance / Security Deposit"),
    ("eviction_notice", ["evict", "eviction", "vacate", "notice period",
                         "notice to vacate", "terminate the tenancy",
                         "ask to vacate", "leave the premises"],
     "Khali Karne ka Notice (Eviction / Notice)"),
    ("rent_increase", ["rent increase", "increase in rent", "increase the rent",
                       "rent will increase", "rent shall increase",
                       "annual increase", "yearly increase", "kiraya barh"],
     "Kiraya Barhana (Rent Increase)"),
    ("maintenance", ["maintenance", "repair", "repairs", "marammat",
                     "whitewash", "painting", "fixing", "upkeep"],
     "Marammat (Maintenance)"),
    ("lock_in", ["lock-in", "lock in period", "lockin", "minimum period",
                 "cannot terminate", "early termination", "lock-in period"],
     "Lock-in Period"),
    ("utilities", ["utility", "utilities", "electricity", "gas bill",
                   "water bill", "bijli", "sui gas"],
     "Utilities (Bijli / Gas / Pani)"),
    ("subletting", ["sublet", "sub-letting", "sub tenant", "assign the tenancy",
                    "transfer the tenancy"],
     "Subletting"),
    ("termination", ["terminate", "termination", "cancel the agreement",
                     "end the agreement", "breach"],
     "Agreement Khatam Karna (Termination)"),
]

CATEGORY_LABELS = {c: label for c, _, label in CATEGORY_RULES}
CATEGORY_LABELS["other"] = "Dusri Shart (Other Clause)"


def classify_clause(text: str) -> str:
    low = text.lower()
    for category, keywords, _ in CATEGORY_RULES:
        if any(kw in low for kw in keywords):
            return category
    return "other"


# ---------------------------------------------------------------------------
# Risk Agent — documented, rule-based, per category
# ---------------------------------------------------------------------------
# Risk levels: green = normal / tenant-friendly, amber = check / negotiate,
# red = risky for the tenant, push back before signing.

def score_clause(category: str, text: str, numbers: dict) -> tuple:
    """Return (risk, reason_en, reason_roman_urdu)."""
    low = text.lower()

    if category == "security_deposit":
        months = numbers["months"]
        amounts = numbers["amounts_rs"]
        if months and max(months) > 3:
            return ("red",
                    f"Security deposit is {int(max(months))} months' rent — more than the usual 2–3 months.",
                    f"Advance {int(max(months))} mahine ka kiraya hai — aam tor par 2–3 mahine hota hai, ye zyada hai.")
        if amounts and len(amounts) >= 2 and amounts[0] > 0:
            # amounts[0] is usually the rent; a deposit much larger than 3x rent is a flag
            pass
        if months and max(months) == 3:
            return ("amber",
                    "Security deposit is 3 months' rent — at the high end of normal.",
                    "Advance 3 mahine ka kiraya hai — normal ki upper limit par hai.")
        if "non-refundable" in low or "non refundable" in low:
            return ("red",
                    "Deposit is marked non-refundable — you may never get it back.",
                    "Advance non-refundable likha hai — ye wapas milna mushkil hai.")
        return ("green",
                "Deposit terms look normal.",
                "Advance ki shart normal lagti hai.")

    if category == "eviction_notice":
        days = numbers["days"]
        if days and min(days) < 30:
            return ("red",
                    f"Only {int(min(days))} days' notice before eviction — too short to find a new place.",
                    f"Sirf {int(min(days))} din ka notice hai — naya ghar dhoondne ke liye bohot kam waqt hai.")
        if "immediately" in low or "without notice" in low:
            return ("red",
                    "Landlord can ask you to leave immediately / without notice.",
                    "Malik-e-makan bina notice ke foran nikal sakta hai — ye khatarnak hai.")
        if days and min(days) == 30:
            return ("amber",
                    "30 days' notice — the minimum you should accept.",
                    "30 din ka notice hai — ye minimum hai, is se kam bilkul na manzoor karein.")
        return ("green",
                "Notice period looks fair.",
                "Notice period munasib lagta hai.")

    if category == "rent_increase":
        pcts = numbers["percent"]
        if pcts and max(pcts) > 10:
            return ("red",
                    f"Rent can rise {int(max(pcts))}% — more than the usual 5–10% a year.",
                    f"Kiraya {int(max(pcts))}% tak barh sakta hai — aam tor par saal mein 5–10% hota hai.")
        if "landlord may increase" in low and not pcts:
            return ("amber",
                    "Rent increase is allowed but no limit is written — the amount is open-ended.",
                    "Kiraya barhane ki ijazat hai lekin limit nahi likhi — kitna barhega, ye khula hai.")
        if pcts:
            return ("green",
                    f"Rent increase is capped at {int(max(pcts))}% — a clear limit.",
                    f"Kiraya barhne ki limit {int(max(pcts))}% likhi hai — ye clear hai.")
        return ("amber",
                "Rent increase clause exists but the terms are unclear — ask for a written cap.",
                "Kiraya barhane ki shart hai lekin tafseel clear nahi — likhi hui limit mangwayein.")

    if category == "lock_in":
        months = numbers["months"]
        years = numbers["years"]
        total_months = (max(months) if months else 0) + (max(years) * 12 if years else 0)
        if total_months > 12:
            return ("amber",
                    f"Lock-in of {int(total_months)} months — you cannot leave early without a penalty.",
                    f"{int(total_months)} mahine ka lock-in hai — jaldi chhorne par jurmana dena par sakta hai.")
        if "penalty" in low or "forfeit" in low:
            return ("amber",
                    "Early exit carries a penalty — check how much before signing.",
                    "Jaldi chhorne par jurmana hai — kitna hai, ye pehle confirm karein.")
        return ("green",
                "Lock-in terms look normal.",
                "Lock-in ki shart normal lagti hai.")

    if category == "maintenance":
        if "tenant shall bear all" in low or "tenant is responsible for all" in low \
                or "all repairs" in low and "tenant" in low:
            return ("amber",
                    "Tenant bears all repair costs — major repairs are normally the landlord's job.",
                    "Saari marammat kirayedar ke zimme hai — bari marammat aam tor par malik ki hoti hai.")
        if "landlord" in low and ("repair" in low or "maintain" in low):
            return ("green",
                    "Landlord takes care of major repairs — fair.",
                    "Bari marammat malik karega — ye munasib hai.")
        return ("amber",
                "Maintenance responsibility is not clearly split — ask who pays for major repairs.",
                "Marammat ki zimmedari clear nahi — bari marammat kaun karega, ye likhwayein.")

    if category == "termination":
        if "either party" in low or "both parties" in low:
            return ("green",
                    "Both sides can end the agreement with the same notice — fair.",
                    "Dono taraf agreement khatam kar sakte hain, barabar notice ke sath — ye munasib hai.")
        if "landlord may terminate" in low and "tenant may terminate" not in low:
            return ("red",
                    "Only the landlord can end the agreement — the tenant has no equal right.",
                    "Sirf malik agreement khatam kar sakta hai, kirayedar ka barabar ka haq nahi likha.")
        return ("amber",
                "Termination clause exists — check both sides have the same right and notice.",
                "Khatam karne ki shart hai — dono taraf ka barabar haq aur notice check karein.")

    if category == "subletting":
        if "not allowed" in low or "prohibited" in low or "shall not sublet" in low:
            return ("amber",
                    "Subletting is not allowed — normal, but note it if you ever need to share the place.",
                    "Subletting ki ijazat nahi — aam baat hai, lekin zehan mein rakhein.")
        return ("green",
                "Subletting terms look normal.",
                "Subletting ki shart normal lagti hai.")

    if category == "utilities":
        if "tenant" in low and ("pay" in low or "bear" in low):
            return ("green",
                    "Utilities are the tenant's responsibility — normal.",
                    "Bijli/gas/pani kirayedar ke zimme — ye normal hai.")
        return ("green",
                "Utilities clause looks normal.",
                "Utilities ki shart normal lagti hai.")

    if category == "rent":
        return ("green",
                "Rent amount and due date are stated — keep the receipt of every payment.",
                "Kiraya aur tareekh likhi hai — har payment ki receipt sambhal kar rakhein.")

    return ("green",
            "No obvious risk in this clause.",
            "Is shart mein koi wazeh khatra nazar nahi aaya.")


# ---------------------------------------------------------------------------
# Explainer Agent — Roman Urdu summaries
# ---------------------------------------------------------------------------

CATEGORY_SUMMARY = {
    "rent": "Ye shart kiraye ki raqam aur uski tareekh ke baare mein hai.",
    "security_deposit": "Ye shart advance / security deposit ke baare mein hai — kitna dena hai aur wapas kab milega.",
    "eviction_notice": "Ye shart batati hai ke malik-e-makan aap ko kitne din ke notice par ghar khali karne ko keh sakta hai.",
    "rent_increase": "Ye shart batati hai ke kiraya kab aur kitna barh sakta hai.",
    "maintenance": "Ye shart batati hai ke ghar ki marammat ka kharcha kaun uthayega.",
    "lock_in": "Ye shart batati hai ke aap ko kam se kam kitne arse tak ghar mein rehna hi hoga.",
    "utilities": "Ye shart bijli, gas aur pani ke bills ke baare mein hai.",
    "subletting": "Ye shart batati hai ke kya aap ghar kisi aur ko kiraye par de sakte hain.",
    "termination": "Ye shart batati hai ke agreement kis tarah khatam ho sakta hai.",
    "other": "Ye shart agreement ki ek aam shart hai.",
}


def explain_clause(category: str, text: str) -> str:
    """One plain Roman Urdu sentence explaining a clause."""
    base = CATEGORY_SUMMARY.get(category, CATEGORY_SUMMARY["other"])
    numbers = extract_numbers(text)
    extra = ""
    if numbers["amounts_rs"]:
        extra = " Is mein Rs " + ", ".join(
            f"{v:,.0f}" for v in numbers["amounts_rs"][:2]) + " ka zikr hai."
    elif numbers["months"]:
        extra = f" Is mein {int(max(numbers['months']))} mahine ka zikr hai."
    elif numbers["days"]:
        extra = f" Is mein {int(min(numbers['days']))} din ka zikr hai."
    return base + extra


def overall_summary(clauses: list) -> str:
    """Whole-document Roman Urdu summary."""
    reds = sum(1 for c in clauses if c["risk"] == "red")
    ambers = sum(1 for c in clauses if c["risk"] == "amber")
    total = len(clauses)
    if total == 0:
        return "Is document mein koi shart nahi mili. Kripya text dobara check karein."
    if reds == 0 and ambers == 0:
        return (f"Is agreement mein kul {total} shartein hain aur koi bhi khatarnak shart "
                "nazar nahi aayi. Phir bhi sign karne se pehle ek dafa lawyer se check karwa lein.")
    parts = [f"Is agreement mein kul {total} shartein hain."]
    if reds:
        parts.append(f"{reds} shart {'hai' if reds == 1 else 'hain'} jo aap ke liye khatarnak "
                     "ho sakti hain (laal nishan).")
    if ambers:
        parts.append(f"{ambers} shart par baat-cheet karke behtar shart likhwani chahiye "
                     "(peela nishan).")
    parts.append("Sign karne se pehle in sharton par malik-e-makan se baat karein, "
                 "aur aakhri faisla lawyer se mashwara karke karein.")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Full pipeline — the four agents in order
# ---------------------------------------------------------------------------

def analyze_text(text: str) -> dict:
    """Run Reader → Explainer → Risk over raw document text.

    Returns a dict ready for the API / DB. ``generation_mode`` is always
    ``rule-based-demo``; nothing here calls an LLM.
    """
    doc_type = detect_document_type(text)
    raw_clauses = split_clauses(text)
    # The header/intro lines before clause 1 ("RENT AGREEMENT", parties)
    # are not a clause — drop the preamble whenever numbered clauses exist.
    if any(c["number"] != 0 for c in raw_clauses):
        raw_clauses = [c for c in raw_clauses if c["number"] != 0]
    clauses = []
    for raw in raw_clauses:
        category = classify_clause(raw["text"])
        numbers = extract_numbers(raw["text"])
        risk, reason_en, reason_ru = score_clause(category, raw["text"], numbers)
        clauses.append({
            "number": raw["number"],
            "text": raw["text"],
            "category": category,
            "category_label": CATEGORY_LABELS[category],
            "risk": risk,
            "risk_reason_en": reason_en,
            "risk_reason_roman_urdu": reason_ru,
            "explanation_roman_urdu": explain_clause(category, raw["text"]),
            "numbers": numbers,
        })
    reds = sum(1 for c in clauses if c["risk"] == "red")
    ambers = sum(1 for c in clauses if c["risk"] == "amber")
    overall = "green"
    if reds:
        overall = "red"
    elif ambers:
        overall = "amber"
    return {
        "document_type": doc_type,
        "generation_mode": GENERATION_MODE,
        "disclaimer": DISCLAIMER,
        "summary_roman_urdu": overall_summary(clauses),
        "summary_en": (
            f"{len(clauses)} clauses analysed: {reds} red, {ambers} amber. "
            "Review the flagged clauses before signing."
        ),
        "overall_risk": overall,
        "red_count": reds,
        "amber_count": ambers,
        "clauses": clauses,
    }


# ---------------------------------------------------------------------------
# Drafter Agent — reply-letter template (rule-based, editable)
# ---------------------------------------------------------------------------

DRAFT_TEMPLATE = """Subject: Rent Agreement ki chand sharton par guzarish — {property}

Respected {landlord_name},

Assalam-o-Alaikum. Main {tenant_name}, {property} ka kirayedar hoon. Rent agreement par sign karne se pehle main chand sharton par aap se guzarish karna chahta hoon:

{flagged_points}

Meri guzarish hai ke:
1. Security deposit 2 mahine ke kiraye tak rakha jaye aur wapas karne ki tareekh likhi jaye.
2. Ghar khali karne ke liye kam se kam 30 din ka notice dono taraf se likha jaye.
3. Saalana kiraya barhane ki aik wazeh limit (masalan 10% tak) likhi jaye.
4. Bari marammat ki zimmedari malik-e-makan ki likhi jaye.

In tabdeeliyon ke baad main khushi se agreement par sign kar dunga. Aap ke jawab ka muntazir rahunga.

Shukriya,
{tenant_name}
{date}
"""

# Clauses the draft always asks to fix, with the ask per clause.
DRAFT_ASKS = {
    "security_deposit": "Advance / security deposit ki raqam kam ki jaye aur wapas karne ki shart wazeh likhi jaye.",
    "eviction_notice": "Ghar khali karne ke notice ki muddat kam se kam 30 din rakhi jaye.",
    "rent_increase": "Kiraya barhane ki aik wazeh saalana limit likhi jaye.",
    "maintenance": "Bari marammat ki zimmedari malik-e-makan ki likhi jaye.",
    "lock_in": "Lock-in period kam kiya jaye ya jaldi chhorne ki shart naram ki jaye.",
    "termination": "Agreement khatam karne ka haq dono taraf ke liye barabar likha jaye.",
}


def generate_draft(analysis: dict, tenant_name: str = "Kirayedar",
                   landlord_name: str = "Malik-e-Makan",
                   property_address: str = "mentioned property",
                   date: str = "") -> dict:
    """Build the reply letter from the flagged (amber/red) clauses."""
    flagged = [c for c in analysis["clauses"] if c["risk"] in ("red", "amber")]
    points = []
    for c in flagged:
        ask = DRAFT_ASKS.get(c["category"],
                             "Is shart ki wazahat aur behtar shart likhi jaye.")
        points.append(
            f"- Shart {c['number']} ({c['category_label']} — {c['risk'].upper()}): "
            f"{c['risk_reason_roman_urdu']} {ask}")
    if not points:
        points.append("- Koi khatarnak shart nahi mili — agreement munasib lagta hai, "
                      "phir bhi sign karne se pehle lawyer se check karwa lein.")
    body = DRAFT_TEMPLATE.format(
        property=property_address,
        landlord_name=landlord_name,
        tenant_name=tenant_name,
        flagged_points="\n".join(points),
        date=date or "________",
    )
    return {
        "draft_type": "tenant_reply_letter",
        "title": "Rent Agreement — Reply Letter (Draft)",
        "body": body,
        "flagged_clause_numbers": [c["number"] for c in flagged],
        "generation_mode": GENERATION_MODE,
        "disclaimer": DISCLAIMER,
    }
