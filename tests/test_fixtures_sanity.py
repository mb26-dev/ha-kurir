"""Every mail fixture is anonymised and carries complete expectations."""

import json
import re
import unittest
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "mails"
STATES = {"", "ordered", "packed", "shipped", "in_transit", "out_for_delivery", "failed_attempt", "delivered", "cancelled", "returned"}


class FixtureSanityTest(unittest.TestCase):
    def test_every_fixture_has_expectations(self):
        files = sorted(FIXTURES.glob("*.json"))
        self.assertGreater(len(files), 40)
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            for key in ("sender", "subject", "received", "text", "expect"):
                self.assertIn(key, data, path.name)
            exp = data["expect"]
            self.assertEqual(set(exp), {"order_numbers", "status", "tracking_numbers", "items"}, path.name)
            self.assertIn(exp["status"], STATES, path.name)

    def test_no_personal_data(self):
        for path in FIXTURES.glob("*.json"):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r"(?i)bergmann|googlemail|81180|chong phli", path.name)
            self.assertIsNone(re.search(r"\b0\d{9}\b", text), path.name)


if __name__ == "__main__":
    unittest.main()
