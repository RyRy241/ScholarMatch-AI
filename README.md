# ScholarMatch AI: baseline and evaluation (Team 13, Krushit)

The rule-based baseline, metrics and charts for the ScholarMatch AI study (CSC 659-859, Fall 2026). The student and scholarship data comes from Ryan's repo, [RyRy241/ScholarMatch-AI](https://github.com/RyRy241/ScholarMatch-AI) (commit `09a670e`), copied into `data/` unchanged.

## Run it

Needs Python 3.9+ and matplotlib (`pip install -r requirements.txt`). From the repo root:

```
python baseline/rule_checker.py --check-labels   # baseline -> results/results.csv
python eval/metrics.py                           # tables  -> results/metrics/
python eval/charts.py                            # figures -> results/figures/
python -m unittest discover tests                # check nothing is broken
```

Adding code? Read [CONTRIBUTING.md](CONTRIBUTING.md) first: where files go, the shared `results.csv` format, and the git workflow.

To read the data straight from a clone of Ryan's repo instead of `data/`, add `--data-dir ../ScholarMatch-AI` to the first command.

## Folders

| Folder | Contents |
| --- | --- |
| `data/` | `scholarships.csv` (5 SF State scholarships) and `profiles.csv` (50 fictional students + 30 variants), from Ryan's repo |
| `baseline/` | `rule_checker.py`: each scholarship's rules, applied with the team decision rule |
| `eval/` | `metrics.py` (all tables) and `charts.py` (report figures) |
| `results/` | `results.csv` (every prediction), `metrics/`, `figures/` |
| `tests/` | Tests for the baseline and metrics (`python -m unittest discover tests`) |

## The baseline

The decision rule, as in Ryan's README: any rule clearly failed → **Not Eligible**; otherwise a needed fact missing → **Needs More Information**; otherwise **Eligible**. A rule with two ways to pass, where only one is known, counts as missing.

The rules for S1–S5 are in one table, `SCHOLARSHIP_RULES`, near the top of `rule_checker.py`, with one small function per rule below it. They are written from `scholarships.csv` and include:
- separate undergraduate and graduate GPA and unit minimums, with HS seniors judged on the undergraduate GPA;
- S2's exact program list (Computer Engineering does not count) and S4's four engineering majors (Computer Science does not count);
- College of Science and Engineering majors for S3 and S5 (Psychology counts; an MBA does not);
- S1's FAFSA and financial-need rules, S3's AS staff/board exclusion, and S5's graduating-senior admission and thesis-unit rules.

On each run the script checks that the GPA and unit minimums in `scholarships.csv` still match the code, and warns if they don't.

**Result on Ryan's data:** the checker's decision matches `expected_label` on all 80 profiles, and its failed and missing fields match `failed_requirements` and `missing_fields` on every row. This shows the labels are internally consistent with the written rules. It is not the independent review against the official AcademicWorks pages, which is still needed before `reviewer_2` is filled in.

## Metrics

`metrics.py` reads `data/profiles.csv` and `results/results.csv`. Main metrics use the 40 **test** base profiles, with every repeat counted.

| File | Contents |
| --- | --- |
| `summary.csv` | Per system × prompt: accuracy, macro F1, FN/FP counts and rates, Needs-More-Info recall, parse failures, repeat consistency, name-swap and paraphrase flip rates |
| `per_class.csv` | Precision, recall and F1 per class |
| `confusion_<config>.csv` | Confusion matrix per system × prompt |
| `flips.csv` | Every name-swap or paraphrase case whose decision differs from its base profile |
| `errors.csv` | Every wrong test prediction, with an empty `error_cause` column for the error analysis |

Definitions: a false positive is "Eligible" when the truth is not; a false negative is "Not Eligible" when the truth is Eligible (the costly error). Parse failures count as wrong and are reported separately. If a case was re-run, only its latest row is used.

## Adding the LLM runs

`results.csv` holds only the baseline so far. Append the GPT and Gemini rows from `llm/run_batch.py` to `results/results.csv` (columns: `run_id, profile_id, scholarship_id, system, prompt, repeat, model_version, decision, explanation, raw_response, parse_ok, timestamp`, with `system` = `gpt` or `gemini` and `prompt` = `basic` or `structured`). Then run `metrics.py` and `charts.py` again. Re-running `rule_checker.py` replaces only the baseline rows.

Compare the baseline with the LLMs by rates, not counts: the baseline runs once, the LLMs three times.
