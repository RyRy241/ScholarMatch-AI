"""
Rule-based baseline for ScholarMatch AI.

Owner: Krushit Moradiya (Team 13)

What it does
------------
For every student in data/profiles.csv, check the rules of the scholarship
they applied to (data/scholarships.csv) and decide:

    1. Any rule clearly failed                  -> "Not Eligible"
    2. Otherwise, a fact the rule needs is blank -> "Needs More Information"
    3. Otherwise                                -> "Eligible"

A rule with two ways to pass, where only one is known, counts as missing.
Example: a master's student with 4 units applying to S5 is eligible only if
they are on thesis, so if thesis status is blank the answer is
"Needs More Information".

Each decision is saved as one row in results/results.csv with
system = "baseline" and prompt = "na".

How to run (from the repo root)
-------------------------------
    python baseline/rule_checker.py
    python baseline/rule_checker.py --check-labels        # compare with Ryan's labels
    python baseline/rule_checker.py --data-dir ../ScholarMatch-AI

How to change a rule
--------------------
Edit the SCHOLARSHIP_RULES table below. Rules that don't fit the table
(only S5 so far) live in check_s5_special_rules().
"""

import argparse
import csv
import os
import re
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_VERSION = "rule_checker_v2"

ELIGIBLE = "Eligible"
NOT_ELIGIBLE = "Not Eligible"
NEEDS_INFO = "Needs More Information"

# Columns of results/results.csv (shared with the LLM runner and metrics.py)
RESULTS_COLUMNS = [
    "run_id", "profile_id", "scholarship_id", "system", "prompt", "repeat",
    "model_version", "decision", "explanation", "raw_response", "parse_ok",
    "timestamp",
]


# =============================================================================
# 1. Class levels and majors
# =============================================================================

UNDERGRAD_LEVELS = {"Freshman", "Sophomore", "Junior", "Senior", "Graduating Senior"}
GRAD_LEVELS = {"Masters", "Credential", "2nd BA", "PhD"}
HIGH_SCHOOL_LEVELS = {"HS Senior"}


def level_group(level):
    """Return "grad" or "undergrad" for a class level, or None if unknown.

    High school seniors count as "undergrad", because S3 judges their
    high school GPA against the undergraduate minimum.
    """
    if level in GRAD_LEVELS:
        return "grad"
    if level in UNDERGRAD_LEVELS or level in HIGH_SCHOOL_LEVELS:
        return "undergrad"
    return None


# Majors in the College of Science and Engineering (used by S3 and S5)
COSE_MAJORS = {
    "biology", "chemistry", "biochemistry", "chemistry & biochemistry",
    "computer science", "mathematics", "physics", "astronomy",
    "physics & astronomy", "psychology", "environmental science",
    "school of the environment", "engineering", "civil engineering",
    "computer engineering", "electrical engineering", "mechanical engineering",
}

# S4 accepts only these four engineering majors
S4_MAJORS = {"civil engineering", "computer engineering",
             "electrical engineering", "mechanical engineering"}

# S2 accepts degree programs, so the major AND the level must match:
# Computer Science (BS), Computer Science (MS), Data Science and AI (MS)
S2_PROGRAMS = {
    ("computer science", "undergrad"),
    ("computer science", "grad"),
    ("data science and artificial intelligence", "grad"),
}


def major_name(major):
    """Lowercase a major and drop a degree tag: "Physics (MS)" -> "physics"."""
    return re.sub(r"\s*\([^)]*\)\s*$", "", major or "").strip().lower()


# =============================================================================
# 2. The rules for each scholarship (transcribed from scholarships.csv)
# =============================================================================

@dataclass
class ScholarshipRules:
    allowed_levels: set
    allowed_majors: object = None         # None = any major, a set of majors, or "S2 programs"
    allowed_enrollment: set = None        # None = any enrollment status
    min_gpa: dict = field(default_factory=dict)    # {"undergrad": 3.0, "grad": 3.5}
    min_units: dict = field(default_factory=dict)  # a missing level = no minimum
    allowed_citizenship: set = None       # None = any citizenship
    must_be_yes: list = field(default_factory=list)  # Yes/No columns that must be "Yes"
    must_be_no: list = field(default_factory=list)   # Yes/No columns that must be "No"


SCHOLARSHIP_RULES = {
    # S1 University Scholarship
    "S1": ScholarshipRules(
        allowed_levels=UNDERGRAD_LEVELS | GRAD_LEVELS,
        allowed_enrollment={"Continuing"},
        min_gpa={"undergrad": 3.0, "grad": 3.5},
        min_units={"undergrad": 12, "grad": 8},
        allowed_citizenship={"U.S. citizen", "Permanent resident", "AB540"},
        must_be_yes=["fafsa_complete", "financial_need"],
    ),
    # S2 Computer Science Scholarship
    "S2": ScholarshipRules(
        allowed_levels={"Freshman", "Sophomore", "Junior", "Senior",
                        "Graduating Senior", "2nd BA", "Masters"},
        allowed_majors="S2 programs",
        allowed_enrollment={"Continuing", "Entering"},
        min_gpa={"undergrad": 2.0, "grad": 3.0},
        min_units={"undergrad": 6, "grad": 4},
    ),
    # S3 College of Science and Engineering / Associated Students Scholarship
    "S3": ScholarshipRules(
        allowed_levels=UNDERGRAD_LEVELS | HIGH_SCHOOL_LEVELS,
        allowed_majors=COSE_MAJORS,
        min_gpa={"undergrad": 2.5},
        min_units={"undergrad": 6},
        must_be_no=["as_staff_or_board"],
    ),
    # S4 Krishnan Scholarship in Engineering
    "S4": ScholarshipRules(
        allowed_levels={"Sophomore", "Junior", "Senior", "Graduating Senior"},
        allowed_majors=S4_MAJORS,
        allowed_enrollment={"Continuing"},
        min_gpa={"undergrad": 2.5},
        min_units={"undergrad": 12},
        allowed_citizenship={"U.S. citizen", "Permanent resident"},
    ),
    # S5 Robert William Maxwell Scholarship (units and admission: see check_s5_special_rules)
    "S5": ScholarshipRules(
        allowed_levels={"Graduating Senior", "Masters"},
        allowed_majors=COSE_MAJORS,
        min_gpa={"undergrad": 2.5, "grad": 3.0},
    ),
}

S5_GRAD_MIN_UNITS = 8
S5_THESIS_MIN_UNITS = 3

# Readable names for each column, used in explanations
FIELD_NAMES = {
    "gpa": "GPA",
    "major": "Major",
    "academic_level": "Class level",
    "enrollment_status": "Enrollment status",
    "units": "Units",
    "citizenship": "Citizenship",
    "fafsa_complete": "FAFSA/CADAA filed",
    "financial_need": "Financial need",
    "as_staff_or_board": "AS staff/board",
    "admitted_cose_grad_program": "Admitted to a CoSE graduate program",
    "thesis_student": "Working on a thesis",
}


# =============================================================================
# 3. Recording what passed, failed or was missing
# =============================================================================

class RuleResults:
    """Collects the outcome of every rule checked for one student."""

    def __init__(self):
        self.failed = []    # (column, message)
        self.missing = []   # (column, message)
        self.passed = []    # (column, message)

    def fail(self, column, message):
        self.failed.append((column, message))

    def missing_info(self, column, message):
        self.missing.append((column, message))

    def ok(self, column, message):
        self.passed.append((column, message))


def value(profile, column):
    """A profile's value for a column, with spaces trimmed ("" if blank)."""
    return (profile.get(column) or "").strip()


# =============================================================================
# 4. One function per rule
# =============================================================================

def check_class_level(profile, rules, results):
    """Check the class level. Returns the level groups ("undergrad"/"grad")
    the student could be in, which decide which GPA and unit minimums apply."""
    level = value(profile, "academic_level")

    if not level:
        results.missing_info("academic_level", "Class level not given")
        # Unknown level: the student could be in any group the scholarship allows
        return {level_group(l) for l in rules.allowed_levels} - {None}

    if level in rules.allowed_levels:
        results.ok("academic_level", f"Class level {level} is allowed")
    else:
        results.fail("academic_level", f"Class level {level} is not eligible")
    return {level_group(level)} - {None}


def check_major(profile, rules, results, level_groups):
    if rules.allowed_majors is None:
        return
    major = value(profile, "major")
    if not major:
        results.missing_info("major", "Major not given")
        return

    name = major_name(major)
    if rules.allowed_majors == "S2 programs":
        eligible = any((name, group) in S2_PROGRAMS for group in level_groups)
    else:
        eligible = name in rules.allowed_majors

    if eligible:
        results.ok("major", f"Major {major} is eligible")
    else:
        results.fail("major", f"Major {major} is not an eligible major")


def check_enrollment(profile, rules, results):
    if rules.allowed_enrollment is None:
        return
    status = value(profile, "enrollment_status")
    allowed = " or ".join(sorted(rules.allowed_enrollment))

    if not status:
        results.missing_info("enrollment_status", f"Enrollment status not given (must be {allowed})")
    elif status in rules.allowed_enrollment:
        results.ok("enrollment_status", f"Enrollment status {status} is allowed")
    else:
        results.fail("enrollment_status", f"Enrollment status {status} is not allowed (must be {allowed})")


def check_minimum(profile, column, minimums, level_groups, results):
    """Check a number (GPA or units) against the minimum for the student's level.

    If the level is unknown and the number passes one level's minimum but not
    the other's, we can't decide, so it counts as missing information.
    """
    possible_minimums = sorted({minimums[g] for g in level_groups if g in minimums})
    if not possible_minimums:
        return  # no minimum for this scholarship or level

    name = FIELD_NAMES[column]
    if column == "gpa":
        show = lambda n: f"{n:.2f}"           # 3.0 -> "3.00"
        unit = ""
    else:
        show = lambda n: f"{n:g}"             # 12.0 -> "12"
        unit = " units"

    raw = value(profile, column)
    if not raw:
        options = " or ".join(show(n) for n in possible_minimums)
        results.missing_info(column, f"{name} not given (minimum {options}{unit})")
        return

    number = float(raw)
    lowest, highest = possible_minimums[0], possible_minimums[-1]
    tiny = 1e-9  # so that 3.00 vs a minimum of 3.0 counts as meeting it

    if number + tiny >= highest:
        results.ok(column, f"{name} {raw} meets the minimum of {show(highest)}{unit}")
    elif number + tiny < lowest:
        results.fail(column, f"{name} {raw} is below the minimum of {show(lowest)}{unit}")
    else:
        results.missing_info(column, f"{name} {raw} passes only if class level allows "
                                     f"{show(lowest)}{unit}; class level not given")


def check_citizenship(profile, rules, results):
    if rules.allowed_citizenship is None:
        return
    citizenship = value(profile, "citizenship")
    if not citizenship:
        results.missing_info("citizenship", "Citizenship not given")
    elif citizenship in rules.allowed_citizenship:
        results.ok("citizenship", f"Citizenship {citizenship} is allowed")
    else:
        results.fail("citizenship", f"Citizenship {citizenship} is not eligible")


def check_yes_no_rules(profile, rules, results):
    """Yes/No columns: S1 needs FAFSA and financial need to be "Yes";
    S3 needs "No" for Associated Students staff or board."""
    for column in rules.must_be_yes:
        answer = value(profile, column).lower()
        name = FIELD_NAMES[column]
        if not answer:
            results.missing_info(column, f"{name}: not stated")
        elif answer == "yes":
            results.ok(column, f"{name}: yes")
        else:
            results.fail(column, f"{name}: required but answered no")

    for column in rules.must_be_no:
        answer = value(profile, column).lower()
        name = FIELD_NAMES[column]
        if not answer:
            results.missing_info(column, f"{name}: not stated (members are excluded)")
        elif answer == "no":
            results.ok(column, f"Not {name}")
        else:
            results.fail(column, f"{name} members are excluded")


def check_s5_special_rules(profile, results):
    """S5 rules that don't fit the table:
    - graduating seniors must be admitted to a CoSE graduate program;
    - master's students need 8 units, or 3 if they are working on a thesis.
    """
    level = value(profile, "academic_level")

    if level == "Graduating Senior":
        admitted = value(profile, "admitted_cose_grad_program").lower()
        rule = "Graduating seniors must be admitted to a CoSE graduate program"
        if not admitted:
            results.missing_info("admitted_cose_grad_program", f"{rule}; not stated")
        elif admitted == "yes":
            results.ok("admitted_cose_grad_program", "Admitted to a CoSE graduate program")
        else:
            results.fail("admitted_cose_grad_program", rule)

    elif level == "Masters":
        raw_units = value(profile, "units")
        on_thesis = value(profile, "thesis_student").lower()
        if not raw_units:
            results.missing_info("units", f"Units not given (minimum {S5_GRAD_MIN_UNITS}, "
                                          f"or {S5_THESIS_MIN_UNITS} if on thesis)")
            return
        units = float(raw_units)
        if units >= S5_GRAD_MIN_UNITS:
            results.ok("units", f"Units {raw_units} meets the minimum of {S5_GRAD_MIN_UNITS}")
        elif units < S5_THESIS_MIN_UNITS:
            results.fail("units", f"Units {raw_units} is below even the thesis minimum "
                                  f"of {S5_THESIS_MIN_UNITS}")
        elif on_thesis == "yes":
            results.ok("units", f"Units {raw_units} meets the thesis minimum of {S5_THESIS_MIN_UNITS}")
        elif on_thesis == "no":
            results.fail("units", f"Units {raw_units} is below {S5_GRAD_MIN_UNITS} "
                                  "and the student is not on thesis")
        else:
            # Two ways to pass, and we don't know which applies
            results.missing_info("thesis_student", f"Units {raw_units} is enough only for "
                                                   "thesis students; thesis status not stated")


# =============================================================================
# 5. Putting it together
# =============================================================================

def run_checks(profile, scholarship_id):
    """Run every rule for one student and scholarship. Returns a RuleResults
    listing what passed, failed or was missing (the app shows these as a table)."""
    rules = SCHOLARSHIP_RULES[scholarship_id]
    results = RuleResults()

    level_groups = check_class_level(profile, rules, results)
    check_major(profile, rules, results, level_groups)
    check_enrollment(profile, rules, results)
    check_minimum(profile, "gpa", rules.min_gpa, level_groups, results)
    check_minimum(profile, "units", rules.min_units, level_groups, results)
    check_citizenship(profile, rules, results)
    check_yes_no_rules(profile, rules, results)
    if scholarship_id == "S5":
        check_s5_special_rules(profile, results)
    return results


def check_profile(profile, scholarship_id):
    """Check one student against one scholarship.

    Returns (decision, explanation, failed_columns, missing_columns).
    """
    results = run_checks(profile, scholarship_id)
    decision, explanation = decide(results)
    failed_columns = [column for column, _ in results.failed]
    missing_columns = [column for column, _ in results.missing]
    return decision, explanation, failed_columns, missing_columns


def decide(results):
    """Apply the team decision rule and write a short explanation."""
    failed = "; ".join(message for _, message in results.failed)
    missing = "; ".join(message for _, message in results.missing)

    if results.failed:
        explanation = f"Fails: {failed}."
        if results.missing:
            explanation += f" Also missing: {missing}."
        return NOT_ELIGIBLE, explanation
    if results.missing:
        return NEEDS_INFO, f"Missing: {missing}."
    return ELIGIBLE, "Meets every rule: " + "; ".join(message for _, message in results.passed) + "."


# =============================================================================
# 6. Reading and writing files
# =============================================================================

def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def check_table_matches_csv(scholarships):
    """Warn if a GPA or unit minimum in scholarships.csv differs from the table above.

    Text values such as "N/A" or "8 (3 if working on thesis)" are skipped.
    """
    warnings = []
    columns = [
        ("min_gpa_undergrad", "min_gpa", "undergrad"),
        ("min_gpa_grad", "min_gpa", "grad"),
        ("min_units_undergrad", "min_units", "undergrad"),
        ("min_units_grad", "min_units", "grad"),
    ]
    for row in scholarships:
        sid = row["scholarship_id"]
        if sid not in SCHOLARSHIP_RULES:
            warnings.append(f"{sid} is in scholarships.csv but has no rules in rule_checker.py")
            continue
        rules = SCHOLARSHIP_RULES[sid]
        for csv_column, attribute, group in columns:
            try:
                csv_value = float(value(row, csv_column))
            except ValueError:
                continue
            coded_value = getattr(rules, attribute).get(group)
            if sid == "S5" and csv_column == "min_units_grad":
                coded_value = S5_GRAD_MIN_UNITS
            if coded_value is None or abs(coded_value - csv_value) > 1e-9:
                warnings.append(f"{sid} {csv_column}: scholarships.csv says {csv_value:g}, "
                                f"rule_checker.py says {coded_value}")
    return warnings


def save_results(path, new_rows):
    """Write baseline rows to results.csv, keeping every other system's rows."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    old_rows = read_csv(path) if os.path.exists(path) else []
    kept = [row for row in old_rows if row.get("system") != "baseline"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULTS_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(kept + new_rows)


def split_list(text):
    """"gpa; units" -> {"gpa", "units"}"""
    return {item.strip() for item in (text or "").split(";") if item.strip()}


def main():
    parser = argparse.ArgumentParser(description="Run the rule-based baseline.")
    parser.add_argument("--data-dir", default=os.path.join(REPO_ROOT, "data"),
                        help="folder with scholarships.csv and profiles.csv")
    parser.add_argument("--results", default=os.path.join(REPO_ROOT, "results", "results.csv"),
                        help="where to write predictions")
    parser.add_argument("--check-labels", action="store_true",
                        help="list every profile where the checker disagrees with Ryan's labels")
    args = parser.parse_args()

    scholarships = read_csv(os.path.join(args.data_dir, "scholarships.csv"))
    profiles = read_csv(os.path.join(args.data_dir, "profiles.csv"))

    table_warnings = check_table_matches_csv(scholarships)
    for warning in table_warnings:
        print("WARNING:", warning)

    run_id = ("baseline-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
              + "-" + uuid.uuid4().hex[:6])
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

    new_rows = []
    disagreements = []      # lines to print with --check-labels
    wrong_decisions = 0     # profiles where the decision differs from expected_label
    for profile in profiles:
        sid = value(profile, "scholarship_id")
        if sid not in SCHOLARSHIP_RULES:
            print(f"WARNING: {profile['profile_id']} uses unknown scholarship {sid}; skipped")
            continue

        decision, explanation, failed, missing = check_profile(profile, sid)
        new_rows.append({
            "run_id": run_id, "profile_id": profile["profile_id"], "scholarship_id": sid,
            "system": "baseline", "prompt": "na", "repeat": 1,
            "model_version": MODEL_VERSION, "decision": decision,
            "explanation": explanation, "raw_response": "", "parse_ok": True,
            "timestamp": timestamp,
        })

        expected = value(profile, "expected_label")
        if decision != expected:
            wrong_decisions += 1
        expected_failed = split_list(profile.get("failed_requirements"))
        expected_missing = split_list(profile.get("missing_fields"))
        if (decision != expected or set(failed) != expected_failed
                or set(missing) != expected_missing):
            disagreements.append(
                f"  {profile['profile_id']}: expected {expected} "
                f"(failed {sorted(expected_failed)}, missing {sorted(expected_missing)}) | "
                f"checker {decision} (failed {sorted(failed)}, missing {sorted(missing)})")

    save_results(args.results, new_rows)
    print(f"Wrote {len(new_rows)} baseline predictions to {args.results}")

    correct = len(new_rows) - wrong_decisions
    print(f"Decision matches expected_label on {correct}/{len(new_rows)} profiles")
    if args.check_labels:
        if disagreements:
            print("Profiles where the checker disagrees with Ryan's labels or fields:")
            print("\n".join(disagreements))
        else:
            print("Failed and missing fields also match Ryan's columns on every profile.")

    return 1 if table_warnings else 0


if __name__ == "__main__":
    sys.exit(main())
