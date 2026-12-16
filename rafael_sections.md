# Rafael's draft report sections

> Replace bracketed notes after the team freezes and verifies the results. Do not
> report unverified numbers or treat the app as an award decision system.

## Introduction

Scholarship applications can take time to screen because each award may have
different requirements for GPA, major, academic level, enrollment, residency, and
other criteria. This project examines whether a rule-based checker and large
language models can support preliminary scholarship screening while giving
students clear explanations. We compare a rule-based baseline with GPT and Gemini
using basic and structured prompts on fictional student profiles and five
scholarships. Our central question is whether these systems can identify likely
eligibility consistently and explain their results accurately enough to support
human review.

The project evaluates model accuracy, false-positive and false-negative errors,
handling of missing information, repeat consistency, response to profile
paraphrases and name changes, and explanation quality. These measures matter
because an incorrect screening result could discourage an eligible student or
mislead an ineligible applicant. The system is therefore designed as a screening
aid; final eligibility must be checked against the scholarship provider's
official requirements.

## Application

ScholarMatch AI is a Streamlit prototype. A user selects a scholarship and enters
GPA, major, academic level, enrollment status, and state of residence. The app
shows the source requirements, a preliminary result, and a table that compares
each structured requirement with the student's information. Users can choose the
rule-based baseline or, when the team's clients are connected, GPT or Gemini and
the basic or structured prompt.

The app follows the shared decision rule: a clear failed requirement produces
“Not Eligible”; when no requirement is clearly failed but required information is
missing, the result is “Needs More Information”; otherwise the result is
“Eligible.” Free-text criteria are surfaced for human review instead of being
treated as verified structured rules. The interface repeats that screening is
not an award decision and links users to the official scholarship page.

## Results to add after evaluation

- Best-performing method and metric: [insert verified result and cite results file/table].
- False negatives and false positives: [insert counts and brief interpretation].
- Needs More Information recall: [insert verified result].
- Repeat and paraphrase consistency: [insert verified result].
- Name-swap decision flips: [insert count/rate and describe each flip].
- Explainability score and scoring agreement: [insert verified result].

## Conclusion

The evaluation suggests [insert conclusion supported by the final metrics]. The
results should be interpreted in light of the project's limits: five
scholarships, fictional profiles, a finite set of prompts and model versions,
and requirements that may include subjective criteria. Even when a system
returns “Eligible,” it cannot confirm that an applicant will receive an award or
that every official rule has been represented correctly. The app is best treated
as an early screening aid, with a person checking the official scholarship page
before relying on a result.
