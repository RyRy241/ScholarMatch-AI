"""
Tests for baseline/rule_checker.py.

Run from the repo root:
    python -m unittest discover tests

Each test builds a small student profile and checks the decision.
Add a test here whenever you change a rule or find a tricky case.
"""

import csv
import os
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO_ROOT, "baseline"))

from rule_checker import (ELIGIBLE, NEEDS_INFO, NOT_ELIGIBLE,  # noqa: E402
                          check_profile)


def student(**fields):
    """A profile that passes every S1-S4 undergrad rule; override fields to test one rule."""
    profile = {
        "gpa": "3.50", "major": "Computer Science", "academic_level": "Junior",
        "enrollment_status": "Continuing", "units": "12", "citizenship": "U.S. citizen",
        "fafsa_complete": "Yes", "financial_need": "Yes", "as_staff_or_board": "No",
        "admitted_cose_grad_program": "", "thesis_student": "",
    }
    profile.update(fields)
    return profile


def decision(profile, scholarship_id):
    return check_profile(profile, scholarship_id)[0]


class TestDecisionRule(unittest.TestCase):

    def test_eligible_when_every_rule_passes(self):
        self.assertEqual(decision(student(), "S1"), ELIGIBLE)

    def test_blank_required_field_needs_more_information(self):
        self.assertEqual(decision(student(gpa=""), "S1"), NEEDS_INFO)

    def test_a_failed_rule_beats_a_missing_field(self):
        # Fails citizenship AND has no GPA: the decision rule says Not Eligible
        profile = student(citizenship="International (F-1 visa)", gpa="")
        self.assertEqual(decision(profile, "S1"), NOT_ELIGIBLE)

    def test_blank_field_is_fine_when_no_rule_uses_it(self):
        # S2 has no citizenship rule
        self.assertEqual(decision(student(citizenship=""), "S2"), ELIGIBLE)


class TestGpaAndUnits(unittest.TestCase):

    def test_gpa_exactly_at_minimum_passes(self):
        self.assertEqual(decision(student(gpa="3.00"), "S1"), ELIGIBLE)

    def test_gpa_just_below_minimum_fails(self):
        self.assertEqual(decision(student(gpa="2.99"), "S1"), NOT_ELIGIBLE)

    def test_graduate_students_need_the_higher_gpa(self):
        grad = student(academic_level="Masters", major="Education (MA)", units="9", gpa="3.49")
        self.assertEqual(decision(grad, "S1"), NOT_ELIGIBLE)   # grad minimum is 3.5

    def test_undergrad_part_time_fails_full_time_rule(self):
        self.assertEqual(decision(student(units="9"), "S1"), NOT_ELIGIBLE)


class TestMajors(unittest.TestCase):

    def test_computer_engineering_is_not_a_cs_major_for_s2(self):
        self.assertEqual(decision(student(major="Computer Engineering"), "S2"), NOT_ELIGIBLE)

    def test_computer_science_is_not_an_engineering_major_for_s4(self):
        self.assertEqual(decision(student(), "S4"), NOT_ELIGIBLE)

    def test_psychology_is_in_the_college_of_science_and_engineering(self):
        self.assertEqual(decision(student(major="Psychology"), "S3"), ELIGIBLE)

    def test_degree_tag_is_ignored(self):
        grad = student(major="Physics (MS)", academic_level="Masters", units="8", gpa="3.2")
        self.assertEqual(decision(grad, "S5"), ELIGIBLE)


class TestS5SpecialRules(unittest.TestCase):

    def masters(self, units, thesis):
        return student(major="Biology (MS)", academic_level="Masters", gpa="3.4",
                       units=units, thesis_student=thesis)

    def test_three_units_is_enough_on_thesis(self):
        self.assertEqual(decision(self.masters("3", "Yes"), "S5"), ELIGIBLE)

    def test_four_units_without_thesis_fails(self):
        self.assertEqual(decision(self.masters("4", "No"), "S5"), NOT_ELIGIBLE)

    def test_four_units_with_unknown_thesis_needs_more_information(self):
        self.assertEqual(decision(self.masters("4", ""), "S5"), NEEDS_INFO)

    def test_graduating_senior_must_be_admitted_to_grad_program(self):
        senior = student(academic_level="Graduating Senior", gpa="2.7",
                         admitted_cose_grad_program="No")
        self.assertEqual(decision(senior, "S5"), NOT_ELIGIBLE)


class TestRyansData(unittest.TestCase):
    """The checker should agree with every expected_label in data/profiles.csv."""

    def test_matches_every_expected_label(self):
        path = os.path.join(REPO_ROOT, "data", "profiles.csv")
        with open(path, newline="", encoding="utf-8-sig") as f:
            profiles = list(csv.DictReader(f))
        for profile in profiles:
            with self.subTest(profile=profile["profile_id"]):
                got = decision(profile, profile["scholarship_id"])
                self.assertEqual(got, profile["expected_label"])


if __name__ == "__main__":
    unittest.main()
