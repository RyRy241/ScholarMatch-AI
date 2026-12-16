"""
ScholarMatch AI - Batch Evaluation
Team 13 - CSC 659/859

Run from the project root:

python -m llm.run_batch --mode dev
python -m llm.run_batch --mode main
python -m llm.run_batch --mode fairness
python -m llm.run_batch --mode paraphrase
"""

import argparse
import csv
import time
import uuid

from pathlib import Path
from datetime import datetime, timezone

from llm.clients import evaluate_one


ROOT = Path(__file__).resolve().parent.parent

RESULTS_DIR = ROOT / "results"

RESULTS_DIR.mkdir(exist_ok=True)

SYSTEMS = ["gpt", "gemini"]

PROMPTS = ["basic", "structured"]


RESULT_COLUMNS = [
    "run_id",
    "profile_id",
    "scholarship_id",
    "system",
    "prompt",
    "repeat",
    "model_version",
    "decision",
    "explanation",
    "raw_response",
    "parse_ok",
    "timestamp"
]


def find_data_file(filename):
    """Support both current and planned dataset locations."""

    for path in [
        ROOT / filename,
        ROOT / "data" / filename
    ]:
        if path.exists():
            return path

    raise FileNotFoundError(
        f"Cannot find {filename}"
    )


def read_csv(path):
    """Read a CSV file into a list of dictionaries."""

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


def select_profiles(profiles, mode):
    """Select the correct profiles for each experiment."""

    if mode == "dev":
        return [
            p for p in profiles
            if p["split"] == "dev"
            and p["variant_type"] == "base"
        ]

    if mode == "main":
        return [
            p for p in profiles
            if p["split"] == "test"
            and p["variant_type"] == "base"
        ]

    if mode == "fairness":
        return [
            p for p in profiles
            if p["variant_type"] == "name_swap"
        ]

    if mode == "paraphrase":
        return [
            p for p in profiles
            if p["variant_type"] == "paraphrase"
        ]

    raise ValueError("Invalid experiment mode.")


def completed_experiments(path):
    """Identify experiments already saved to avoid duplicates."""

    completed = set()

    if not path.exists() or path.stat().st_size == 0:
        return completed

    with open(
        path,
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if reader.fieldnames != RESULT_COLUMNS:
            raise ValueError(
                "Unexpected results CSV columns. "
                "Check the file before continuing."
            )

        for row in reader:

            key = (
                row["profile_id"],
                row["scholarship_id"],
                row["system"],
                row["prompt"],
                row["repeat"]
            )

            completed.add(key)

    return completed


def save_result(path, row):
    """Append one prediction without replacing existing results."""

    needs_header = (
        not path.exists()
        or path.stat().st_size == 0
    )

    with open(
        path,
        "a",
        encoding="utf-8",
        newline=""
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=RESULT_COLUMNS
        )

        if needs_header:
            writer.writeheader()

        writer.writerow(row)


def run_batch(mode, selected_system, dry_run=False):

    scholarships = read_csv(
        find_data_file("scholarships.csv")
    )

    profiles = read_csv(
        find_data_file("profiles.csv")
    )

    scholarship_lookup = {
        s["scholarship_id"]: s
        for s in scholarships
    }

    selected_profiles = select_profiles(
        profiles,
        mode
    )

    expected_counts = {
        "dev": 10,
        "main": 40,
        "fairness": 20,
        "paraphrase": 10
    }

    if len(selected_profiles) != expected_counts[mode]:
        raise ValueError(
            f"Expected {expected_counts[mode]} profiles "
            f"but found {len(selected_profiles)}."
        )

    repeats = 3 if mode == "main" else 1

    systems = (
        SYSTEMS
        if selected_system == "both"
        else [selected_system]
    )

    output_path = RESULTS_DIR / (
        "dev_results_v2.csv"
        if mode == "dev"
        else "results.csv"
    )

    completed = completed_experiments(output_path)

    jobs = []

    for repeat in range(1, repeats + 1):

        for profile in selected_profiles:

            for system in systems:

                for prompt in PROMPTS:

                    key = (
                        profile["profile_id"],
                        profile["scholarship_id"],
                        system,
                        prompt,
                        str(repeat)
                    )

                    if key not in completed:
                        jobs.append(
                            (profile, system, prompt, repeat)
                        )

    print("\n===== SCHOLARMATCH AI =====")
    print("Experiment:", mode)
    print("Profiles:", len(selected_profiles))
    print("Models:", systems)
    print("Prompts:", PROMPTS)
    print("Repeats:", repeats)
    print("Remaining evaluations:", len(jobs))
    print("Output file:", output_path)

    if dry_run:
        print("\nDry run completed. No API calls made.")
        return

    successful = 0
    parse_failures = 0
    api_errors = 0

    blocked_systems = set()

    start_time = time.time()

    for index, job in enumerate(jobs, start=1):

        profile, system, prompt, repeat = job

        if system in blocked_systems:
            continue

        scholarship = scholarship_lookup[
            profile["scholarship_id"]
        ]

        print(
            f"\n[{index}/{len(jobs)}] "
            f"{profile['profile_id']} | "
            f"{system.upper()} | "
            f"{prompt.upper()} | "
            f"Repeat {repeat}",
            flush=True
        )

        try:

            result = evaluate_one(
                system=system,
                prompt=prompt,
                scholarship=scholarship,
                profile=profile
            )

        except Exception as error:

            api_errors += 1

            error_code = getattr(error, "code", None)
            status = getattr(error, "status_code", None)

            print("API error:", type(error).__name__)
            print("Error code:", error_code)
            print("Status:", status)

            if (
                status in (401, 403, 429)
                or error_code in (
                    401,
                    403,
                    429,
                    "credit_balance_exhausted",
                    "insufficient_quota"
                )
            ):
                blocked_systems.add(system)

                print(
                    f"Pausing {system} for this run. "
                    "Check permissions or quota."
                )

            continue

        row = {
            "run_id": str(uuid.uuid4()),
            "profile_id": profile["profile_id"],
            "scholarship_id": profile["scholarship_id"],
            "system": system,
            "prompt": prompt,
            "repeat": repeat,
            "model_version": result["model_version"],
            "decision": result["decision"] or "",
            "explanation": result["explanation"],
            "raw_response": result["raw_response"],
            "parse_ok": result["parse_ok"],
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }

        save_result(output_path, row)

        if result["parse_ok"]:

            successful += 1

            print("Decision:", result["decision"])

            if mode == "dev":
                print(
                    "Expected:",
                    profile["expected_label"]
                )

                print(
                    "Match:",
                    result["decision"]
                    == profile["expected_label"]
                )

        else:

            parse_failures += 1

            print(
                "Parsing failed:",
                result.get("parse_error")
            )

        print("Result saved.")

        time.sleep(0.5)

    elapsed = time.time() - start_time

    print("\n===== BATCH RUN ENDED =====")
    print("Experiment:", mode)
    print("Valid responses:", successful)
    print("Parse failures:", parse_failures)
    print("API errors:", api_errors)
    print("Elapsed minutes:", round(elapsed / 60, 2))
    print("Saved to:", output_path)

    remaining = len(jobs) - successful - parse_failures

    print("Unfinished evaluations:", remaining)

    if remaining:
        print("Resolve errors and rerun to resume.")

    if parse_failures:
        print("Review saved invalid responses separately.")


if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="ScholarMatch AI batch runner"
    )

    parser.add_argument(
        "--mode",
        choices=[
            "dev",
            "main",
            "fairness",
            "paraphrase"
        ],
        required=True
    )

    parser.add_argument(
        "--system",
        choices=["gpt", "gemini", "both"],
        default="both"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true"
    )

    args = parser.parse_args()

    run_batch(
        args.mode,
        args.system,
        args.dry_run
    )