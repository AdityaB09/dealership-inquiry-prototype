import unittest
import tempfile
from pathlib import Path

from forms import classify_submission
from submission_store import SubmissionStore


class SubmissionAcceptanceTests(unittest.TestCase):

    def test_http_200_accepted(self):
        self.assertEqual(
            classify_submission([], [
                {"status": 200, "rejected": False}
            ]),
            "ACCEPTED"
        )

    def test_http_202_accepted(self):
        self.assertEqual(
            classify_submission([], [
                {"status": 202, "rejected": False}
            ]),
            "ACCEPTED"
        )

    def test_explicit_confirmation(self):
        self.assertEqual(
            classify_submission(["Thank you"], []),
            "CONFIRMED"
        )

    def test_http_rejection(self):
        self.assertEqual(
            classify_submission([], [
                {"status": 400, "rejected": True}
            ]),
            "FAILED_SUBMISSION"
        )

    def test_application_rejection(self):
        self.assertEqual(
            classify_submission([], [
                {"status": 200, "rejected": True}
            ]),
            "FAILED_SUBMISSION"
        )

    def test_missing_evidence(self):
        self.assertEqual(
            classify_submission([], []),
            "UNVERIFIED"
        )

    def test_accepted_duplicate_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SubmissionStore(
                Path(directory) / "test.sqlite3"
            )

            self.assertTrue(store.reserve("test"))
            store.finish("test", "ACCEPTED")

            self.assertEqual(store.status("test"), "ACCEPTED")
            self.assertFalse(store.reserve("test"))
            self.assertFalse(store.reserve_verified_retry("test"))

    def test_failed_submission_duplicate_blocked(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SubmissionStore(
                Path(directory) / "test.sqlite3"
            )

            self.assertTrue(store.reserve("test"))
            store.finish("test", "FAILED_SUBMISSION")

            self.assertFalse(store.reserve("test"))
            self.assertFalse(store.reserve_verified_retry("test"))


if __name__ == "__main__":
    unittest.main()
