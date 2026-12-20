import unittest

from platform_inventory import valid_candidate


class PlatformInventoryTests(unittest.TestCase):
    BASE = "https://dealer.example/new-vehicles/"
    VIN = "JTDB4MEE4V3055128"

    def test_valid_vehicle(self):
        self.assertEqual(
            valid_candidate(
                self.BASE,
                "/new-toyota-" + self.VIN,
                self.VIN,
            ),
            "https://dealer.example/new-toyota-" + self.VIN,
        )

    def test_template_rejected(self):
        self.assertIsNone(valid_candidate(
            self.BASE, "/%7B%7BvdpUrl%7D%7D", self.VIN
        ))

    def test_external_origin_rejected(self):
        self.assertIsNone(valid_candidate(
            self.BASE, "https://other.example/new-car", self.VIN
        ))

    def test_invalid_vin_rejected(self):
        self.assertIsNone(valid_candidate(
            self.BASE, "/new-car", "INVALID"
        ))

    def test_used_vehicle_rejected(self):
        self.assertIsNone(valid_candidate(
            self.BASE, "/used-car-" + self.VIN, self.VIN
        ))

    def test_payment_link_rejected(self):
        self.assertIsNone(valid_candidate(
            self.BASE,
            "/new-car?open-payment=1",
            self.VIN,
        ))
