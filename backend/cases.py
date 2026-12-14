"""Case search + related-cases logic — pure, deterministic, testable.

Relatedness is computed from fields the user can see, in this order:
  1. Same FIR number        -> "Same FIR"
  2. Explicitly cited case   -> "Cited case"
  3. Same party name        -> "Same party"
  4. Same law / section     -> "Same law / section"
A case related in several ways is listed once, with the strongest reason.
No live court data is involved here: this runs over the seeded DEMO cases
and user-entered cases in our own database.
"""

import re

from .models import CASE_STATUSES


def normalize(text: str) -> str:
    """Lowercase, strip punctuation — for party / FIR / number matching."""
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def _party_names(case) -> set:
    names = set()
    for raw in (case.petitioner, case.respondent):
        # "Ahmed Raza v State" style titles are split on " v " / " vs ".
        for part in re.split(r"\s+v(?:s\.?)?\s+", raw or "", flags=re.IGNORECASE):
            part = normalize(part)
            if len(part) >= 4 and part not in {"state", "federation", "the state"}:
                names.add(part)
    return names


def search_cases(cases, q: str = "", court: str = "", case_type: str = "",
                 status: str = "") -> list:
    """Filter a list of LegalCase rows.

    q matches (case-insensitive substring, normalised): case number, FIR,
    petitioner, respondent, section/law, title, court. court / case_type /
    status are exact filters (empty = no filter). An invalid status filter
    returns no rows rather than everything.
    """
    qn = normalize(q)
    out = []
    for c in cases:
        if court and c.court != court:
            continue
        if case_type and c.case_type != case_type:
            continue
        if status:
            if status not in CASE_STATUSES:
                return []
            if c.status != status:
                continue
        if qn:
            hay = normalize(" ".join([
                c.case_number, c.fir_number, c.petitioner, c.respondent,
                c.section_law, c.title, c.court, c.case_type]))
            # Match on the normalised string AND on the raw digits (so
            # "123/2025" still matches "FIR 123/2025").
            if qn not in hay and q.strip() not in " ".join([
                    c.case_number, c.fir_number]):
                continue
        out.append(c)
    return out


def related_cases(target, all_cases: list) -> list:
    """Return [{case, reason}] for every case related to ``target``."""
    target_fir = normalize(target.fir_number)
    target_parties = _party_names(target)
    target_section = normalize(target.section_law)
    cited = {normalize(x) for x in (target.cited_case_numbers or "").split(",")
             if normalize(x)}
    target_no = normalize(target.case_number)

    related = {}  # case id -> (case, reason, strength)
    for c in all_cases:
        if c.id == target.id:
            continue
        c_no = normalize(c.case_number)
        reason = None
        strength = 0
        if target_fir and target_fir == normalize(c.fir_number):
            reason, strength = "Same FIR", 4
        elif c_no in cited or target_no in {normalize(x) for x in (c.cited_case_numbers or "").split(",") if normalize(x)}:
            reason, strength = "Cited case", 3
        elif target_parties & _party_names(c):
            reason, strength = "Same party", 2
        elif target_section and target_section == normalize(c.section_law):
            reason, strength = "Same law / section", 1
        if reason:
            key = c.id
            if key not in related or strength > related[key][2]:
                related[key] = (c, reason, strength)
    ordered = sorted(related.values(), key=lambda t: (-t[2], t[0].case_number))
    return [{"case": c, "reason": r} for c, r, _ in ordered]


def status_counts(cases) -> dict:
    """How many cases sit in each status (for the dashboard filters)."""
    counts = {s: 0 for s in CASE_STATUSES}
    for c in cases:
        counts[c.status] = counts.get(c.status, 0) + 1
    return counts
