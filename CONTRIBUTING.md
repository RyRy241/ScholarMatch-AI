# Adding code to this repo

A short guide for Team 13. Read this before your first commit.

## Where things go

| Folder | What goes there | Owner |
| --- | --- | --- |
| `data/` | `scholarships.csv`, `profiles.csv`, copied from [Ryan's repo](https://github.com/RyRy241/ScholarMatch-AI) | Ryan |
| `baseline/` | `rule_checker.py` | Krushit |
| `llm/` | prompts, OpenAI and Gemini clients, batch runner | Atiksha |
| `eval/` | `metrics.py`, `charts.py`, explainability scores | Krushit |
| `app/` | Streamlit app | Rafael |
| `results/` | `results.csv`, `metrics/`, `figures/` (all made by scripts) | everyone |
| `tests/` | one test file per script | whoever changes the script |

If something you need isn't here yet, add your own folder and say what it is in the README's folder table.

## Rules that keep everyone's code working

1. **Don't edit `data/` here.** Data changes go in Ryan's repo first, then get copied over. That way the labels stay double-reviewed in one place.
2. **Don't change the `results.csv` columns.** Every script reads them:
   `run_id, profile_id, scholarship_id, system, prompt, repeat, model_version, decision, explanation, raw_response, parse_ok, timestamp`.
   `system` is `baseline`, `gpt` or `gemini`; `prompt` is `basic`, `structured` or `na`; `decision` is exactly `Eligible`, `Not Eligible` or `Needs More Information`.
3. **Append, don't overwrite.** Add your rows to `results/results.csv` and leave other systems' rows alone. Keep the raw model output in `raw_response` so nothing has to be re-paid.
4. **Never commit API keys.** Put them in a `.env` file. It's already in `.gitignore`.
5. **Run the tests before you push:** `python -m unittest discover tests`. All of them should pass.

## Writing code others can read

- Start each file with a docstring saying what it does and how to run it (see `baseline/rule_checker.py`).
- One small function per step, with a name that says what it does (`check_citizenship`, `find_flips`).
- Use the column names from the CSVs as they are (`academic_level`, not `level` in one file and `year` in another).
- Comment **why**, not what: `# HS seniors use the undergrad GPA minimum (S3 rule)` helps; `# check gpa` doesn't.
- Keep settings (thresholds, file paths, model names) as named constants at the top of the file, not numbers buried in the code.
- When you fix a tricky case, add a test for it in `tests/`.

## Common changes

**A scholarship rule changed.** Edit `SCHOLARSHIP_RULES` in `baseline/rule_checker.py`, add or update a test in `tests/test_rule_checker.py`, then run the tests and `python baseline/rule_checker.py --check-labels`.

**A new scholarship.** Ryan adds it to his repo's CSVs. Then add an entry to `SCHOLARSHIP_RULES` (the script warns if a scholarship has no rules) and re-run the baseline.

**New LLM results.** Append them to `results/results.csv`, then run `python eval/metrics.py` and `python eval/charts.py`.

## Git workflow

1. `git pull` before you start.
2. Work on a branch: `git checkout -b atiksha/gemini-client`.
3. Make small commits with clear messages: `Add retry to Gemini client`, not `fix`.
4. Push the branch and open a pull request. Ask one teammate to look at it before merging into `main`.
