"""
Rule-based eligibility check for the app.

Owner: Rafael (app); rules: baseline/rule_checker.py (Krushit)

The app uses the SAME rules as the evaluation baseline, so a student checked
in the demo gets exactly the answer the report's baseline numbers describe.
This file only turns the rule checker's output into the shape the app shows:

    {
        "decision":     "Eligible" | "Not Eligible" | "Needs More Information",
        "explanation":  one short paragraph,
        "requirements": [ {"requirement", "student_value", "met", "reason"}, ... ],
    }

"met" is "yes", "no" or "unknown", matching the LLM output format.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "baseline"))

from rule_checker import FIELD_NAMES, SCHOLARSHIP_RULES, decide, run_checks  # noqa: E402

# Order of rows in the app's requirements table
MET_ORDER = {"no": 0, "unknown": 1, "yes": 2}


def has_rules_for(scholarship_id):
    return scholarship_id in SCHOLARSHIP_RULES


def evaluate(scholarship, profile):
    """Check one student (a dict of profile columns) against one scholarship row."""
    scholarship_id = str(scholarship.get("scholarship_id", "")).strip()
    if not has_rules_for(scholarship_id):
        raise ValueError(f"No rules are written for scholarship {scholarship_id} in rule_checker.py")

    results = run_checks(profile, scholarship_id)
    decision, explanation = decide(results)

    rows = []
    for met, items in (("no", results.failed), ("unknown", results.missing), ("yes", results.passed)):
        for column, message in items:
            value = str(profile.get(column) or "").strip()
            rows.append({
                "requirement": FIELD_NAMES.get(column, column),
                "student_value": value or "Not provided",
                "met": met,
                "reason": message,
            })
    rows.sort(key=lambda row: MET_ORDER[row["met"]])   # problems first

    return {
        "decision": decision,
        "explanation": explanation,
        "requirements": rows,
        "soft_requirements": str(scholarship.get("other_requirements") or "").strip(),
    }
