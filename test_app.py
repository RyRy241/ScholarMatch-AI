"""
Tests for the app (app/eligibility.py and app/streamlit_app.py).

Run from the repo root:
    python -m unittest discover tests

The Streamlit tests are skipped if streamlit isn't installed.
"""

import csv
import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

from app.eligibility import evaluate  # noqa: E402

try:
    from streamlit.testing.v1 import AppTest
except ImportError:
    AppTest = None

APP_PATH = os.path.join(REPO_ROOT, "app", "streamlit_app.py")


def read_csv(name):
    with open(os.path.join(REPO_ROOT, "data", name), newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class TestAppUsesTheSameRules(unittest.TestCase):
    """The app must give the same answer as the evaluation baseline."""

    def test_app_matches_expected_label_for_every_profile(self):
        scholarships = {s["scholarship_id"]: s for s in read_csv("scholarships.csv")}
        for profile in read_csv("profiles.csv"):
            with self.subTest(profile=profile["profile_id"]):
                result = evaluate(scholarships[profile["scholarship_id"]], profile)
                self.assertEqual(result["decision"], profile["expected_label"])

    def test_problems_are_listed_first(self):
        scholarships = {s["scholarship_id"]: s for s in read_csv("scholarships.csv")}
        student = {"gpa": "2.99", "major": "Sociology", "academic_level": "Junior",
                   "enrollment_status": "Continuing", "units": "12",
                   "citizenship": "U.S. citizen", "fafsa_complete": "Yes", "financial_need": ""}
        result = evaluate(scholarships["S1"], student)
        statuses = [row["met"] for row in result["requirements"]]
        self.assertEqual(result["decision"], "Not Eligible")
        self.assertEqual(statuses, sorted(statuses, key={"no": 0, "unknown": 1, "yes": 2}.get))


@unittest.skipIf(AppTest is None, "streamlit is not installed")
class TestStreamlitApp(unittest.TestCase):

    def run_app(self, scholarship_index, text=None, choices=None, method="Baseline"):
        """Fill in the form and press the button. text/choices map widget labels to values."""
        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        app.selectbox[0].set_value(app.selectbox[0].options[scholarship_index]).run()
        for label, value in (text or {}).items():
            next(w for w in app.text_input if w.label == label).set_value(value)
        for label, value in (choices or {}).items():
            next(w for w in app.selectbox if w.label == label).set_value(value)
        next(w for w in app.radio if w.label == "Screening method").set_value(method)
        app.button[0].click().run()
        return app

    def page_text(self, app):
        return " ".join([m.value for m in app.markdown] + [e.value for e in app.error]
                        + [i.value for i in app.info])

    def test_page_loads_without_errors(self):
        app = AppTest.from_file(APP_PATH, default_timeout=30).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.error), 0)
        self.assertEqual(len(app.selectbox[0].options), len(read_csv("scholarships.csv")))

    def test_eligible_student(self):
        # Same facts as P08: GPA exactly at the S1 minimum
        app = self.run_app(0, text={"GPA": "3.00", "Major": "Sociology", "Units planned next term": "12"},
                           choices={"Class level": "Junior", "Enrollment status at SF State": "Continuing",
                                    "Citizenship": "U.S. citizen",
                                    "FAFSA or CADAA filed and aid file complete?": "Yes",
                                    "Financial need shown on the FAFSA/CADAA?": "Yes"})
        self.assertFalse(app.exception)
        self.assertIn("### Eligible", self.page_text(app))
        self.assertEqual(len(app.dataframe), 1)

    def test_blank_field_asks_for_more_information(self):
        app = self.run_app(0, text={"GPA": "3.50", "Major": "Sociology", "Units planned next term": "12"},
                           choices={"Class level": "Junior", "Enrollment status at SF State": "Continuing",
                                    "Citizenship": "U.S. citizen",
                                    "FAFSA or CADAA filed and aid file complete?": "Yes"})
        self.assertIn("### Needs More Information", self.page_text(app))

    def test_typo_in_gpa_is_caught(self):
        app = self.run_app(0, text={"GPA": "three"})
        self.assertIn("GPA must be a number", self.page_text(app))

    def test_ai_option_without_setup_shows_a_message_not_a_crash(self):
        app = self.run_app(0, text={"GPA": "3.50"}, method="GPT")
        self.assertFalse(app.exception)
        self.assertTrue(app.error, "expected a friendly error when GPT isn't set up")


if __name__ == "__main__":
    unittest.main()
