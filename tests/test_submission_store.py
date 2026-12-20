import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from submission_store import SubmissionStore, inquiry_key


class SubmissionStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.store = SubmissionStore(self.path)

    def test_first_reservation(self):
        self.assertTrue(self.store.reserve("one"))
        self.assertEqual(self.store.status("one"), "RESERVED")

    def test_duplicate_reservation(self):
        self.assertTrue(self.store.reserve("one"))
        self.assertFalse(self.store.reserve("one"))

    def test_confirmed_persistence(self):
        self.store.reserve("one")
        self.store.finish("one", "CONFIRMED")
        reopened = SubmissionStore(self.path)
        self.assertEqual(reopened.status("one"), "CONFIRMED")
        self.assertFalse(reopened.reserve("one"))

    def test_unverified_not_retried(self):
        self.store.reserve("one")
        self.store.finish("one", "UNVERIFIED")
        self.assertFalse(self.store.reserve("one"))

    def test_crash_reservation_not_retried(self):
        self.store.reserve("one")
        reopened = SubmissionStore(self.path)
        self.assertFalse(reopened.reserve("one"))

    def test_validation_failure_not_retried(self):
        self.store.reserve("one")
        self.store.finish("one", "FAILED_VALIDATION")
        self.assertFalse(self.store.reserve("one"))

    def test_concurrent_reservation(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: self.store.reserve("one"), range(8)
            ))
        self.assertEqual(sum(results), 1)

    def test_different_inquiries(self):
        self.assertTrue(self.store.reserve("one"))
        self.assertTrue(self.store.reserve("two"))

    def test_normalized_identity(self):
        first = inquiry_key(
            "https://www.example.com/", "/car",
            {"vin": "ABC123"}, "User@example.com", "202-555-0142"
        )
        second = inquiry_key(
            "https://example.com/", "/other-car",
            {"vin": "abc123"}, "user@example.com", "2025550142"
        )
        self.assertEqual(first, second)

    def test_different_vehicle(self):
        args = ("user@example.com", "2025550142")
        first = inquiry_key(
            "https://example.com/", "/car",
            {"vin": "ABC123"}, *args
        )
        second = inquiry_key(
            "https://example.com/", "/car",
            {"vin": "ABC124"}, *args
        )
        self.assertNotEqual(first, second)
