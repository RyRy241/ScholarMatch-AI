"""
Tests for eval/metrics.py.

Run from the repo root:
    python -m unittest discover tests
"""

import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "eval"))

from metrics import (ELIGIBLE, NEEDS_INFO, NOT_ELIGIBLE, PARSE_FAILURE,  # noqa: E402
                     clean_answer, correctness_metrics, most_common_answer)


def prediction(expected, answer):
    """A minimal prediction: just the true answer and the predicted one."""
    return {"answer": answer, "profile": {"expected_label": expected}}


class TestCorrectness(unittest.TestCase):

    def test_false_negative_is_eligible_student_told_not_eligible(self):
        summary, _, _ = correctness_metrics([prediction(ELIGIBLE, NOT_ELIGIBLE)])
        self.assertEqual(summary["fn_count"], 1)
        self.assertEqual(summary["fp_count"], 0)

    def test_false_positive_includes_needs_more_information_cases(self):
        summary, _, _ = correctness_metrics([prediction(NEEDS_INFO, ELIGIBLE)])
        self.assertEqual(summary["fp_count"], 1)

    def test_parse_failure_counts_as_wrong(self):
        summary, _, _ = correctness_metrics([prediction(ELIGIBLE, ELIGIBLE),
                                             prediction(ELIGIBLE, PARSE_FAILURE)])
        self.assertEqual(summary["accuracy"], 0.5)
        self.assertEqual(summary["parse_failures"], 1)


class TestHelpers(unittest.TestCase):

    def test_clean_answer_accepts_small_variations(self):
        self.assertEqual(clean_answer("  not   eligible "), NOT_ELIGIBLE)
        self.assertEqual(clean_answer("Needs_More_Information"), NEEDS_INFO)
        self.assertEqual(clean_answer("maybe"), PARSE_FAILURE)

    def test_most_common_answer_breaks_ties_with_first_repeat(self):
        self.assertEqual(most_common_answer([NOT_ELIGIBLE, ELIGIBLE]), NOT_ELIGIBLE)
        self.assertEqual(most_common_answer([NOT_ELIGIBLE, ELIGIBLE, ELIGIBLE]), ELIGIBLE)


if __name__ == "__main__":
    unittest.main()
