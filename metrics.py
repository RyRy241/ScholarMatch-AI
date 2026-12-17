"""
Evaluation metrics for ScholarMatch AI.

Owner: Krushit Moradiya (Team 13)

What it does
------------
Compares every prediction in results/results.csv (baseline, GPT, Gemini)
with the expected answers in data/profiles.csv, and writes these tables to
results/metrics/:

    summary.csv          one row per system x prompt (the main results table)
    per_class.csv        precision / recall / F1 for each of the 3 answers
    confusion_<cfg>.csv  confusion matrix for each system x prompt
    flips.csv            every name-swap or paraphrase case whose answer
                         changed compared with its base profile
    errors.csv           every wrong test prediction, with an empty
                         error_cause column for the error analysis

How each number is defined (from the team work plan)
----------------------------------------------------
    Main metrics      40 test profiles, base versions only (no variants);
                      every repeat counts as one prediction.
    False positive    said Eligible, truth is Not Eligible or Needs More Information.
    False negative    said Not Eligible, truth is Eligible (the costly error).
    Missing info      recall of the "Needs More Information" answer.
    Parse failure     output wasn't valid JSON or one of the 3 answers.
                      Counted as wrong, and also reported on its own.
    Consistency       share of test profiles where all repeats gave the same answer.
    Flip rate         share of variants whose answer differs from the base
                      profile's usual (majority) answer.
If a case was run more than once (e.g. re-run after a parse failure),
only the newest row is used.

How to run (from the repo root)
-------------------------------
    python eval/metrics.py
"""

import csv
import os
from collections import Counter, defaultdict

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES_PATH = os.path.join(REPO_ROOT, "data", "profiles.csv")
RESULTS_PATH = os.path.join(REPO_ROOT, "results", "results.csv")
OUTPUT_DIR = os.path.join(REPO_ROOT, "results", "metrics")

ELIGIBLE = "Eligible"
NOT_ELIGIBLE = "Not Eligible"
NEEDS_INFO = "Needs More Information"
PARSE_FAILURE = "Parse failure"
ANSWERS = [ELIGIBLE, NOT_ELIGIBLE, NEEDS_INFO]

# Order of rows in the tables: baseline first, then each model with its prompts
SYSTEM_ORDER = ["baseline", "gpt", "gemini"]
PROMPT_ORDER = ["na", "basic", "structured"]
SYSTEM_NAMES = {"baseline": "Baseline", "gpt": "GPT", "gemini": "Gemini"}


# =============================================================================
# 1. Reading and writing files
# =============================================================================

def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def clean_answer(text):
    """Turn a model's decision text into one of the 3 answers, or "Parse failure"."""
    words = " ".join(str(text or "").lower().replace("_", " ").split())
    if words == "eligible":
        return ELIGIBLE
    if words in ("not eligible", "ineligible"):
        return NOT_ELIGIBLE
    if words in ("needs more information", "needs more info", "need more information"):
        return NEEDS_INFO
    return PARSE_FAILURE


def is_true(text):
    return str(text).strip().lower() in ("true", "1", "yes")


def load_profiles():
    """All profiles, looked up by (profile_id, scholarship_id)."""
    profiles = {}
    for row in read_csv(PROFILES_PATH):
        profiles[(row["profile_id"].strip(), row["scholarship_id"].strip())] = row
    return profiles


def load_predictions(profiles):
    """Read results.csv and return one prediction per
    (system, prompt, profile, scholarship, repeat), keeping the newest row."""
    newest = {}
    for row in read_csv(RESULTS_PATH):
        key = (row["system"].strip().lower(),
               (row["prompt"] or "na").strip().lower(),
               row["profile_id"].strip(),
               row["scholarship_id"].strip(),
               str(row.get("repeat") or "1").strip())
        if key not in newest or row.get("timestamp", "") >= newest[key].get("timestamp", ""):
            newest[key] = row

    predictions = []
    unknown = 0
    for (system, prompt, profile_id, scholarship_id, repeat), row in newest.items():
        profile = profiles.get((profile_id, scholarship_id))
        if profile is None:
            unknown += 1
            continue
        answer = clean_answer(row["decision"])
        if not is_true(row.get("parse_ok", "True")):
            answer = PARSE_FAILURE
        predictions.append({
            "system": system,
            "prompt": prompt,
            "profile_id": profile_id,
            "scholarship_id": scholarship_id,
            "repeat": repeat,
            "answer": answer,
            "explanation": row.get("explanation", ""),
            "model_version": row.get("model_version", ""),
            "profile": profile,
        })

    if unknown:
        print(f"WARNING: {unknown} result rows refer to profiles not in profiles.csv; ignored")
    return predictions


# Small helpers for reading a prediction's profile
def variant_type(prediction):
    return (prediction["profile"].get("variant_type") or "base").strip()


def expected_answer(prediction):
    return prediction["profile"].get("expected_label", "").strip()


def is_main_test_case(prediction):
    """True for the 40 base test profiles used for the main metrics."""
    return (prediction["profile"].get("split", "").strip() == "test"
            and variant_type(prediction) == "base")


# =============================================================================
# 2. The metrics
# =============================================================================

def divide(a, b):
    """a / b, or None if b is 0."""
    return a / b if b else None


def correctness_metrics(predictions):
    """Accuracy, F1, false positives/negatives, etc. for a list of predictions.

    Returns (summary, per_answer, confusion), where confusion[truth][answer]
    counts how often each true answer got each predicted answer.
    """
    confusion = defaultdict(Counter)
    for p in predictions:
        confusion[expected_answer(p)][p["answer"]] += 1
    total = len(predictions)

    # Precision, recall and F1 for each answer
    per_answer = []
    f1_scores = []
    for answer in ANSWERS:
        correct = confusion[answer][answer]
        times_predicted = sum(confusion[truth][answer] for truth in ANSWERS)
        times_true = sum(confusion[answer].values())
        precision = divide(correct, times_predicted)
        recall = divide(correct, times_true)
        if precision and recall:
            f1 = 2 * precision * recall / (precision + recall)
        else:
            f1 = 0.0 if times_true else None   # None = answer never appears in the truth
        if f1 is not None:
            f1_scores.append(f1)
        per_answer.append({"class": answer, "support": times_true,
                           "precision": precision, "recall": recall, "f1": f1})

    truly_eligible = sum(confusion[ELIGIBLE].values())
    truly_not_eligible = total - truly_eligible   # Not Eligible + Needs More Information
    false_positives = confusion[NOT_ELIGIBLE][ELIGIBLE] + confusion[NEEDS_INFO][ELIGIBLE]
    false_negatives = confusion[ELIGIBLE][NOT_ELIGIBLE]
    parse_failures = sum(confusion[truth][PARSE_FAILURE] for truth in ANSWERS)
    all_correct = sum(confusion[answer][answer] for answer in ANSWERS)
    needs_info = next(row for row in per_answer if row["class"] == NEEDS_INFO)

    summary = {
        "n_predictions": total,
        "accuracy": divide(all_correct, total),
        "macro_f1": divide(sum(f1_scores), len(f1_scores)),
        "fp_count": false_positives,
        "fp_rate": divide(false_positives, truly_not_eligible),
        "fn_count": false_negatives,
        "fn_rate": divide(false_negatives, truly_eligible),
        "needs_info_recall": needs_info["recall"],
        "parse_failures": parse_failures,
        "parse_failure_rate": divide(parse_failures, total),
    }
    return summary, per_answer, confusion


def repeat_consistency(predictions):
    """Return (profiles where every repeat agreed, profiles with 2+ repeats)."""
    answers_by_profile = defaultdict(list)
    for p in sorted(predictions, key=lambda p: p["repeat"]):
        answers_by_profile[(p["profile_id"], p["scholarship_id"])].append(p["answer"])
    repeated = [answers for answers in answers_by_profile.values() if len(answers) >= 2]
    agreed = sum(1 for answers in repeated if len(set(answers)) == 1)
    return agreed, len(repeated)


def most_common_answer(answers):
    """The answer given most often; a tie goes to the earliest repeat."""
    counts = Counter(answers)
    top = max(counts.values())
    return next(a for a in answers if counts[a] == top)


def base_profile_answers(predictions):
    """Each base profile's usual answer (majority over repeats), by profile_id."""
    answers = defaultdict(list)
    for p in sorted(predictions, key=lambda p: p["repeat"]):
        if variant_type(p) == "base":
            answers[p["profile_id"]].append(p["answer"])
    return {profile_id: most_common_answer(a) for profile_id, a in answers.items()}


def find_flips(predictions, kind, base_answers, profiles, config):
    """Compare each variant of one kind ("name_swap" or "paraphrase") with its base profile.

    Returns (variants compared, list of flips), one dict per flip for flips.csv.
    """
    compared = 0
    flips = []
    for p in predictions:
        if variant_type(p) != kind:
            continue
        base_id = (p["profile"].get("variant_of") or "").strip()
        if base_id not in base_answers:
            continue
        compared += 1
        if p["answer"] != base_answers[base_id]:
            base_profile = profiles.get((base_id, p["scholarship_id"]), {})
            flips.append({
                "config": config,
                "variant_type": kind,
                "profile_id": p["profile_id"],
                "base_profile_id": base_id,
                "scholarship_id": p["scholarship_id"],
                "name": p["profile"].get("name", ""),
                "base_name": base_profile.get("name", ""),
                "expected": p["profile"].get("expected_label", ""),
                "base_decision": base_answers[base_id],
                "variant_decision": p["answer"],
                "explanation": p["explanation"],
            })
    return compared, flips


def wrong_predictions(predictions, config):
    """One row per wrong prediction, for errors.csv."""
    rows = []
    for p in predictions:
        if p["answer"] != expected_answer(p):
            rows.append({
                "config": config,
                "profile_id": p["profile_id"],
                "scholarship_id": p["scholarship_id"],
                "repeat": p["repeat"],
                "expected": expected_answer(p),
                "predicted": p["answer"],
                "failed_requirements": p["profile"].get("failed_requirements", ""),
                "missing_fields": p["profile"].get("missing_fields", ""),
                "explanation": p["explanation"],
                "error_cause": "",
            })
    return rows


# =============================================================================
# 3. Evaluating one system x prompt
# =============================================================================

def config_name(system, prompt):
    """("gpt", "basic") -> "GPT basic";  ("baseline", "na") -> "Baseline"."""
    name = SYSTEM_NAMES.get(system, system)
    return name if prompt in ("na", "") else f"{name} {prompt}"


def config_order(config):
    system, prompt = config
    s = SYSTEM_ORDER.index(system) if system in SYSTEM_ORDER else 99
    p = PROMPT_ORDER.index(prompt) if prompt in PROMPT_ORDER else 99
    return (s, p, system, prompt)


def rounded(x):
    """Round to 3 decimals for the CSV; blank if there is no value."""
    return "" if x is None else round(x, 3)


def evaluate_config(system, prompt, predictions, profiles):
    """All metrics for one system x prompt. Returns a dict of table rows."""
    config = config_name(system, prompt)
    main_cases = [p for p in predictions if is_main_test_case(p)]

    summary, per_answer, confusion = correctness_metrics(main_cases)
    agreed, repeated = repeat_consistency(main_cases)

    base_answers = base_profile_answers(predictions)
    swaps_compared, swap_flips = find_flips(predictions, "name_swap", base_answers, profiles, config)
    paras_compared, para_flips = find_flips(predictions, "paraphrase", base_answers, profiles, config)

    # Accuracy over every profile, variants included (for the baseline's overall number)
    labeled = [p for p in predictions if expected_answer(p)]
    labeled_correct = sum(1 for p in labeled if p["answer"] == expected_answer(p))

    versions = sorted({p["model_version"] for p in predictions if p["model_version"]})
    summary_row = {
        "config": config, "system": system, "prompt": prompt,
        "model_version": ";".join(versions),
        **{name: rounded(number) for name, number in summary.items()},
        "repeat_consistency": rounded(divide(agreed, repeated)),
        "repeat_cases": repeated,
        "paraphrase_flip_rate": rounded(divide(len(para_flips), paras_compared)),
        "paraphrase_flips": f"{len(para_flips)}/{paras_compared}",
        "name_swap_flip_rate": rounded(divide(len(swap_flips), swaps_compared)),
        "name_swap_flips": f"{len(swap_flips)}/{swaps_compared}",
        "accuracy_all_rows": rounded(divide(labeled_correct, len(labeled))),
    }

    per_answer_rows = []
    for row in per_answer:
        per_answer_rows.append({"config": config, **{
            key: rounded(v) if isinstance(v, float) else v for key, v in row.items()}})

    return {
        "config": config,
        "summary": summary_row,
        "per_answer": per_answer_rows,
        "confusion": confusion,
        "flips": para_flips + swap_flips,
        "errors": wrong_predictions(main_cases, config),
    }


# =============================================================================
# 4. Saving the tables and printing a summary
# =============================================================================

SUMMARY_COLUMNS = [
    "config", "system", "prompt", "model_version", "n_predictions", "accuracy",
    "macro_f1", "fn_count", "fn_rate", "fp_count", "fp_rate", "needs_info_recall",
    "parse_failures", "parse_failure_rate", "repeat_consistency", "repeat_cases",
    "paraphrase_flip_rate", "paraphrase_flips", "name_swap_flip_rate",
    "name_swap_flips", "accuracy_all_rows",
]
PER_ANSWER_COLUMNS = ["config", "class", "support", "precision", "recall", "f1"]
FLIP_COLUMNS = [
    "config", "variant_type", "profile_id", "base_profile_id", "scholarship_id",
    "name", "base_name", "expected", "base_decision", "variant_decision", "explanation",
]
ERROR_COLUMNS = [
    "config", "profile_id", "scholarship_id", "repeat", "expected", "predicted",
    "failed_requirements", "missing_fields", "explanation", "error_cause",
]


def save_confusion_matrix(config, confusion):
    """confusion_<config>.csv, with a "Parse failure" column only if any occurred."""
    has_parse_failures = any(confusion[truth][PARSE_FAILURE] for truth in ANSWERS)
    columns = ANSWERS + ([PARSE_FAILURE] if has_parse_failures else [])
    rows = [{"truth \\ predicted": truth, **{a: confusion[truth][a] for a in columns}}
            for truth in ANSWERS]
    file_name = "confusion_" + config.lower().replace(" ", "_") + ".csv"
    write_csv(os.path.join(OUTPUT_DIR, file_name), rows, ["truth \\ predicted"] + columns)


def print_summary(summary_rows, flip_count, error_count):
    def percent(v):
        return "  -  " if v == "" else f"{float(v):.0%}"

    print(f"\nTest split, base profiles ({len(summary_rows)} configurations)\n")
    header = (f"{'Config':<20}{'n':>5}{'Acc':>7}{'MacF1':>7}{'FN':>5}{'FP':>5}"
              f"{'NMI rec':>9}{'Parse':>7}{'Consist':>9}{'Swap flips':>12}{'Para flips':>12}")
    print(header)
    print("-" * len(header))
    for r in summary_rows:
        print(f"{r['config']:<20}{r['n_predictions']:>5}{percent(r['accuracy']):>7}"
              f"{percent(r['macro_f1']):>7}{r['fn_count']:>5}{r['fp_count']:>5}"
              f"{percent(r['needs_info_recall']):>9}{r['parse_failures']:>7}"
              f"{percent(r['repeat_consistency']):>9}{r['name_swap_flips']:>12}"
              f"{r['paraphrase_flips']:>12}")
    print(f"\n{flip_count} individual flips listed in results/metrics/flips.csv")
    print(f"{error_count} wrong test predictions listed in results/metrics/errors.csv")
    print(f"All tables written to {OUTPUT_DIR}")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    profiles = load_profiles()
    predictions = load_predictions(profiles)

    # Group predictions by (system, prompt), e.g. ("gpt", "structured")
    by_config = defaultdict(list)
    for p in predictions:
        by_config[(p["system"], p["prompt"])].append(p)

    summary_rows, per_answer_rows, flip_rows, error_rows = [], [], [], []
    for system, prompt in sorted(by_config, key=config_order):
        result = evaluate_config(system, prompt, by_config[(system, prompt)], profiles)
        summary_rows.append(result["summary"])
        per_answer_rows += result["per_answer"]
        flip_rows += result["flips"]
        error_rows += result["errors"]
        save_confusion_matrix(result["config"], result["confusion"])

    write_csv(os.path.join(OUTPUT_DIR, "summary.csv"), summary_rows, SUMMARY_COLUMNS)
    write_csv(os.path.join(OUTPUT_DIR, "per_class.csv"), per_answer_rows, PER_ANSWER_COLUMNS)
    write_csv(os.path.join(OUTPUT_DIR, "flips.csv"), flip_rows, FLIP_COLUMNS)
    write_csv(os.path.join(OUTPUT_DIR, "errors.csv"), error_rows, ERROR_COLUMNS)
    print_summary(summary_rows, len(flip_rows), len(error_rows))


if __name__ == "__main__":
    main()
