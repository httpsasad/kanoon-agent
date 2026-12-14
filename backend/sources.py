"""Public sources directory — Layers B and C of the data model.

These are NOT live integrations and KanoonAgent does NOT scrape them.
Each entry tells the user where the data actually lives, what that source
publishes, and how to check it themselves. Live status must be verified on
the court's own portal or with a lawyer.
"""

SOURCES = [
    {
        "id": "paklii",
        "layer": "B — public case-law",
        "name": "PakLII — Pakistan Legal Information Institute",
        "url": "https://www.paklii.org/",
        "what_it_publishes": "Judgments of the Supreme Court, High Courts and tribunals; search by citation, party name, judge, legal provision.",
        "how_to_use": "Search by case citation or party name on paklii.org, then cross-check the status on the court portal.",
        "live_integration": "Link-out only. No public API; do not scrape without checking its terms.",
    },
    {
        "id": "supreme-court",
        "layer": "B/C — judgments + cause lists",
        "name": "Supreme Court of Pakistan",
        "url": "https://www.supremecourt.gov.pk/",
        "what_it_publishes": "Cause lists, judgments/orders, case status for Supreme Court cases.",
        "how_to_use": "Use the court's case-status / cause-list pages for live Supreme Court status.",
        "live_integration": "Link-out only. No public API.",
    },
    {
        "id": "lhc",
        "layer": "C — court status portal",
        "name": "Lahore High Court",
        "url": "https://lhc.gov.pk/",
        "what_it_publishes": "Case status, cause lists, judgments for Lahore High Court cases.",
        "how_to_use": "Check the LHC case-status page with the case number for live status.",
        "live_integration": "Link-out only. No public API.",
    },
    {
        "id": "shc",
        "layer": "C — court status portal",
        "name": "Sindh High Court",
        "url": "http://www.sindhhighcourt.gov.pk/",
        "what_it_publishes": "Case status, cause lists, judgments for Sindh High Court cases.",
        "how_to_use": "Check the SHC case-status page with the case number for live status.",
        "live_integration": "Link-out only. No public API.",
    },
    {
        "id": "ihc",
        "layer": "C — court status portal",
        "name": "Islamabad High Court",
        "url": "https://ihc.gov.pk/",
        "what_it_publishes": "Case status, cause lists, judgments for Islamabad High Court cases.",
        "how_to_use": "Check the IHC case-status page with the case number for live status.",
        "live_integration": "Link-out only. No public API.",
    },
    {
        "id": "phc",
        "layer": "C — court status portal",
        "name": "Peshawar High Court",
        "url": "https://peshawarhighcourt.gov.pk/",
        "what_it_publishes": "Case status, cause lists, judgments for Peshawar High Court cases.",
        "how_to_use": "Check the PHC case-status page with the case number for live status.",
        "live_integration": "Link-out only. No public API.",
    },
]

COURTS = [
    "Supreme Court of Pakistan",
    "Lahore High Court",
    "Sindh High Court",
    "Islamabad High Court",
    "Peshawar High Court",
    "Lahore Civil Court",
    "Lahore Family Court",
    "Karachi District Court",
]

CASE_TYPES = ["Criminal", "Civil", "Family", "Constitutional", "Tax", "Labour"]
