import json
import unittest
from types import SimpleNamespace
from main import allowed_inventory_search, ExecutionBudget, DeadlineExceeded


class NetworkGuardTests(unittest.TestCase):
    def request(self, **overrides):
        data = dict(
            method="POST",
            url="https://hjnrb3s21408ezpfp.a1.typesense.net/multi_search",
            resource_type="xhr",
            post_data=json.dumps({"searches": [{"q": "*"}]})
        )
        data.update(overrides)
        return SimpleNamespace(**data)

    def test_valid_search(self):
        self.assertTrue(allowed_inventory_search(self.request()))

    def test_wrong_host(self):
        self.assertFalse(allowed_inventory_search(self.request(
            url="https://other.example/multi_search"
        )))

    def test_wrong_path(self):
        self.assertFalse(allowed_inventory_search(self.request(
            url="https://hjnrb3s21408ezpfp.a1.typesense.net/write"
        )))

    def test_wrong_method(self):
        self.assertFalse(allowed_inventory_search(self.request(method="PUT")))

    def test_wrong_resource(self):
        self.assertFalse(allowed_inventory_search(self.request(
            resource_type="document"
        )))

    def test_invalid_json(self):
        self.assertFalse(allowed_inventory_search(self.request(post_data="{")))

    def test_empty_searches(self):
        self.assertFalse(allowed_inventory_search(self.request(
            post_data='{"searches":[]}'
        )))

    def test_oversized_searches(self):
        self.assertFalse(allowed_inventory_search(self.request(
            post_data=json.dumps({"searches": [{}] * 21})
        )))

    def test_expired_deadline(self):
        budget = ExecutionBudget(-1)
        with self.assertRaises(DeadlineExceeded):
            budget.check()

    def test_bounded_timeout(self):
        budget = ExecutionBudget(1)
        self.assertLessEqual(budget.timeout(25000), 1000)
