"""Offline regression tests for JOBHUNT AI core logic.

Run from the repository root:
    py -m unittest discover -s tests -v
These tests do not call external job feeds or send email.
"""
import unittest

from matching import calculate_match
from job_search import _clean, _make_job
from approvals import ApprovalCreate


class MatchingTests(unittest.TestCase):
    def test_matching_role_and_skills(self):
        score, skills = calculate_match(
            "MIS Executive",
            "Prepare Excel reports and dashboards.",
            "Data Analytics",
            ["MIS Executive"],
            ["excel", "sql"],
        )
        self.assertGreater(score, 0)
        self.assertIn("excel", skills)
        self.assertNotIn("sql", skills)

    def test_unrelated_role_is_not_matched(self):
        score, skills = calculate_match(
            "Graphic Designer", "Create visual assets.",
            "", ["MIS Executive"], ["excel"]
        )
        self.assertEqual(score, 0)
        self.assertEqual(skills, [])

    def test_senior_role_is_excluded(self):
        score, skills = calculate_match(
            "Senior MIS Analyst", "Excel and SQL reporting.",
            "", ["MIS Analyst"], ["excel", "sql"]
        )
        self.assertEqual(score, 0)
        self.assertEqual(skills, [])


class JobNormalizationTests(unittest.TestCase):
    def test_clean_collapses_whitespace_and_limits_length(self):
        self.assertEqual(_clean("  Data\\n  Analyst  "), "Data Analyst")
        self.assertEqual(_clean("abcdef", limit=3), "abc")

    def test_job_is_normalized_and_scored(self):
        job = _make_job(
            "Test Feed", "123", "MIS Executive", "Example Ltd",
            "India", "Analytics", "Not stated",
            "https://example.com/jobs/123",
            "Prepare Excel reports.",
            ["MIS Executive"], ["excel"]
        )
        self.assertEqual(job["source"], "Test Feed")
        self.assertEqual(job["company"], "Example Ltd")
        self.assertEqual(job["url"], "https://example.com/jobs/123")
        self.assertGreater(job["match_score"], 0)
        self.assertIn("excel", job["matched_skills"])
        self.assertTrue(job["id"].startswith("test feed-"))


class ApprovalValidationTests(unittest.TestCase):
    def test_https_destination_is_accepted(self):
        item = ApprovalCreate(
            action="Review application",
            job_title="MIS Executive",
            destination="https://example.com/apply"
        )
        self.assertEqual(item.destination, "https://example.com/apply")

    def test_non_http_destination_is_rejected(self):
        with self.assertRaises(ValueError):
            ApprovalCreate(
                action="Review application",
                job_title="MIS Executive",
                destination="javascript:alert(1)"
            )


if __name__ == "__main__":
    unittest.main()
