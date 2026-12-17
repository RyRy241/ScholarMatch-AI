# ScholarMatch AI (Team 13)

Can an AI tell students whether they qualify for a scholarship, and can we trust its answer? This repo holds the CSC 659-859 (Fall 2026) study: a rule-based baseline, GPT and Gemini with two prompts each, the evaluation, and a Streamlit app for the demo. The app is for preliminary screening only; students must confirm on the scholarship's official page.

| Folder | What it holds | Owner |
| --- | --- | --- |
| `data/` | `scholarships.csv` (5 SF State scholarships) and `profiles.csv` (50 fictional students + 30 variants), copied unchanged from [RyRy241/ScholarMatch-AI](https://github.com/RyRy241/ScholarMatch-AI) | Ryan |
| `llm/` | Prompts, GPT and Gemini clients, the batch runner that produced the 600 results | Atiksha |
| `baseline/` | `rule_checker.py`: each scholarship's rules with the team decision rule | Krushit |
| `eval/` | `metrics.py` (all tables) and `charts.py` (report figures) | Krushit |
| `app/` | Streamlit app (`streamlit_app.py`), the app's view of the rule checker, the bridge to `llm/` | Rafael |
| `results/` | `results.csv` (every prediction), `metrics/`, `figures/`, explainability scoring sheet | everyone |
| `report/` | Explainability rubric, Rafael's report sections and slides outline | Rafael |
| `tests/` | Tests for the baseline, metrics and app | everyone |

Adding code? Read [CONTRIBUTING.md](CONTRIBUTING.md) first: where files go, the shared `results.csv` format, and the git workflow.

## Setup

Python 3.10 or newer. From the repo root:

```
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

GPT and Gemini need API keys: copy `.env.example` to `.env` and fill in `OPENAI_API_KEY` and `GEMINI_API_KEY`. Never commit `.env`. Everything else works without keys.

## Run the app (demo)

```
streamlit run app/streamlit_app.py
```

Pick a scholarship, enter a student's details (leave unknown ones as "Not provided"), choose Baseline, GPT or Gemini, and press **Check preliminary eligibility**. The answer comes with a requirement-by-requirement table. The Baseline option uses the same `baseline/rule_checker.py` as the evaluation, so the demo gives exactly the answers the report describes. Without API keys, GPT and Gemini show a message saying the key is missing, and Baseline still works.

## Reproduce the results

```
python baseline/rule_checker.py --check-labels   # baseline -> results/results.csv
python eval/metrics.py                           # tables  -> results/metrics/
python eval/charts.py                            # figures -> results/figures/
python -m unittest discover tests                # 29 tests; all should pass
```

The 600 LLM rows are already in `results/results.csv`. To run the models (costs API credits), use `python -m llm.run_batch --mode main` (or `fairness`, `paraphrase`, `dev`), with `--system gpt|gemini|both` and `--dry-run` to see what would run. It appends to `results/results.csv` and skips runs that are already there, so on this repo it reports 0 remaining.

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

## Results included

`results/results.csv` has 680 predictions: the 80 baseline rows plus Atiksha's 600 LLM rows (`atiksha/llm-pipeline`, run on 2026-12-15 with `gpt-5.4-mini-2026-03-17` and `gemini-3.1-flash-lite`). That is 40 test profiles × 3 repeats plus 30 variants × 1 run, for 2 models × 2 prompts. Every response parsed.

| Configuration | Accuracy | Macro F1 | FN | FP | Needs-More-Info recall | Repeat consistency | Name-swap flips | Paraphrase flips |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Baseline | 100% | 1.00 | 0 | 0 | 100% | - | 0/20 | 0/10 |
| GPT basic | 86.7% | 0.84 | 1 | 4 | 70.8% | 95.0% | 1/20 | 1/10 |
| GPT structured | 86.7% | 0.81 | 2 | 9 | 45.8% | 92.5% | 4/20 | 1/10 |
| Gemini basic | 92.5% | 0.91 | 0 | 0 | 100% | 100% | 0/20 | 1/10 |
| Gemini structured | 90.0% | 0.88 | 0 | 0 | 87.5% | 100% | 0/20 | 1/10 |

LLM numbers count all 3 repeats (120 predictions per configuration). Full tables are in `results/metrics/`, figures in `results/figures/`.

**Label note:** 27 of the 53 wrong LLM predictions are on the three eligible S1 test profiles (P03, P04, P08), and 26 of those are "Needs More Information". S1's official text also requires half-time enrollment in the previous fall and spring semesters, which the profiles don't state, so the models' answer is defensible. Leaving those three profiles out, accuracy is 93.7% (GPT basic), 85.6% (GPT structured), 100% (Gemini basic) and 97.3% (Gemini structured).

## Adding more LLM runs

Append new rows to `results/results.csv` (columns: `run_id, profile_id, scholarship_id, system, prompt, repeat, model_version, decision, explanation, raw_response, parse_ok, timestamp`), then run `metrics.py` and `charts.py` again. Re-running `rule_checker.py` replaces only the baseline rows.

Compare the baseline with the LLMs by rates, not counts: the baseline runs once, the LLMs three times.
