# Explainability scoring rubric

Score every explanation on three dimensions. Use whole-number scores from 0 to
2. A complete explanation can receive at most 6 points.

| Dimension | 0 points | 1 point | 2 points |
|---|---|---|---|
| Cites the actual requirement | Does not identify a relevant scholarship requirement, or invents one. | Mentions a requirement, but it is incomplete or imprecise. | Names the applicable requirement accurately and specifically. |
| Matches the student's facts | Uses incorrect student information or gives no factual comparison. | Refers to a fact but leaves the comparison unclear or partly inaccurate. | Accurately connects the student's supplied value to the requirement. |
| Agrees with the decision | The explanation conflicts with the decision or supports the opposite result. | The explanation is partly consistent but leaves a key reason unclear. | The explanation clearly supports the returned decision and its stated reasons. |

## Scoring procedure

1. Score each explanation independently from its text and the corresponding
   scholarship/profile record. Do not infer details that the explanation does
   not state.
2. Add the three scores for `total_0_6`.
3. Use the same `profile_id`, `system`, `prompt`, and `repeat` values to identify
   the explanation being scored. Use a consistent scorer identifier.
4. Double-score the team's selected 10 explanations. Compare each dimension,
   report exact agreement and any agreed resolution, and retain both original
   scorer rows for transparency.
5. Summarize average total and dimension scores by system and prompt. Include the
   number of explanations scored and explain any excluded or unparseable output.

Use `results/explainability_scores_template.csv` as the data-entry sheet. Keep
explanations linked to the source `results.csv` row; do not replace raw outputs
with edited prose.
