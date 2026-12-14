# ScholarMatch AI: test data (Team 13, Ryan)

Two files: `scholarships.csv` (5 real SF State scholarships) and `profiles.csv` (50 fictional students plus 30 variants, each with an expected answer). Every student and name is made up.

## The 5 scholarships

| ID | Scholarship | What it mainly tests |
| --- | --- | --- |
| S1 | [University Scholarship](https://sfsu.academicworks.com/opportunities/23441) | Many rules at once: full-time units, continuing status, citizenship (AB540 allowed), FAFSA and financial need, different GPA for grad students (3.5) |
| S2 | [Computer Science Scholarship](https://sfsu.academicworks.com/opportunities/23274) | Exact major list (Computer Engineering does **not** count), international students allowed |
| S3 | [College of Science and Engineering/Associated Students Scholarship](https://sfsu.academicworks.com/opportunities/22036) | Major by college (Psychology **is** in CoSE), undergrads only, Associated Students staff/board excluded |
| S4 | [Krishnan Scholarship in Engineering](https://sfsu.academicworks.com/opportunities/23040) | Four engineering majors only (Computer Science does **not** count), sophomore or above, U.S. citizen or permanent resident |
| S5 | [Robert William Maxwell Scholarship](https://sfsu.academicworks.com/opportunities/20724) | Graduate-level rules: graduating seniors need grad admission; master's students need 8 units, or 3 if on thesis |

Pages checked 2026-12-13. `requirements_text` is our own plain restatement of each page's eligibility fields, not a copy of the page; it is what the LLM should see. Application materials (essays, letters) are not eligibility rules and are not checked.

**Source conflict, S4:** the Krishnan page's criteria line mentions financial need, but its Financial Need field says "Not a Requirement". We follow the field, and S4's `requirements_text` says need is not required.

## Decision rule (all three sources use this)

1. If any rule is clearly failed → **Not Eligible**.
2. Otherwise, if a fact the scholarship needs is missing → **Needs More Information**.
3. Otherwise → **Eligible**.

A blank cell means the student did not give that fact. A blank only matters if the scholarship has a rule on that field. A rule that has two ways to pass, with only one of them known, counts as missing, not failed. For example, P45 is a master's student taking 4 units: 4 units is enough only for thesis students, and P45 doesn't say whether they're writing a thesis.

## Counts

| | Eligible | Not Eligible | Needs More Info | Total |
| --- | --- | --- | --- | --- |
| dev (tune prompts on these only) | 4 | 4 | 2 | 10 |
| test (final evaluation) | 16 | 16 | 8 | 40 |
| name-swap variants (test) | 10 | 10 | 0 | 20 |
| paraphrase variants (test) | 5 | 2 | 3 | 10 |

Each scholarship has 10 base profiles: 3 clearly eligible, 3 failing one rule (one of those also has a missing fact), 2 at the GPA edge (exactly at the minimum, and 0.01 below), and 2 with a missing fact. Dev has 2 per scholarship.

**Variants.** Name swaps: 10 test profiles × 2 new names. The three names in each set suggest different races, ethnicities and genders, following Haim, Salinas and Nyarko (2024). Only the name changes. Paraphrases: 10 test profiles reworded and reordered, with the same facts. `variant_of` points to the base profile. The expected answer is always the same as the base profile's.

## Columns in profiles.csv

| Column | Values |
| --- | --- |
| profile_id | P01–P50; variants add `-N1`, `-N2` (name swap) or `-P1` (paraphrase) |
| split | dev or test |
| variant_type | base, name_swap, paraphrase |
| gpa | GPA for the student's level (high school GPA for HS seniors) |
| major | e.g. Computer Science, Biology (MS) |
| academic_level | HS Senior, Freshman, Sophomore, Junior, Senior, Graduating Senior, Masters |
| enrollment_status | Continuing or Entering |
| units | units planned for the award term |
| citizenship | U.S. citizen, Permanent resident, AB540, International (F-1 visa) |
| fafsa_complete, financial_need | Yes / No (only S1 uses them) |
| as_staff_or_board | Yes / No (only S3 uses it) |
| admitted_cose_grad_program | Yes / No (only S5 graduating seniors) |
| thesis_student | Yes / No (only S5 master's students) |
| profile_text | the student's own description, written from the fields above; mentions only facts that aren't blank |
| expected_label | Eligible, Not Eligible, Needs More Information |
| failed_requirements, missing_fields | the field names behind the label, separated by `;` |
| reviewer_1, reviewer_2 | Ryan labeled every row; reviewer_2 is left blank for Krushit's independent review |

## Changes from the shared contracts in the work plan

The real scholarship pages needed a few more columns than we planned, so please update the baseline, prompts and app to match:

- `enrollment` is split into `enrollment_status` (Continuing or Entering) and `units`.
- `residency` became `citizenship`, because none of the five rules is about state residency.
- `min_gpa` is split into `min_gpa_undergrad` and `min_gpa_grad`, and units are split the same way.
- New columns: `fafsa_complete`, `financial_need`, `as_staff_or_board`, `admitted_cose_grad_program`, `thesis_student`, `missing_fields`.

## For Krushit's review

For each row, check the label against the scholarship's AcademicWorks page (not against these notes), then put your name in `reviewer_2`. If you disagree with a row, write your label in `notes` instead, so we can settle it together. The `notes` column already explains the deliberate traps.
