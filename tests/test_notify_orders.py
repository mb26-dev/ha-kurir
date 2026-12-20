"""Notification texts for order events."""

import unittest

from _loader import load

no = load("const", "notify_orders")["notify_orders"]

ALL = ("out_for_delivery", "failed_attempt", "delivered", "cancelled", "stuck", "source_failed")


def order_event(state, items=("Bridge rectifier RS607",), shop="lazada"):
    return {"kind": "order", "shop": shop, "order_number": "1143392983396610", "state": state, "items": list(items)}


class BuildMessageTest(unittest.TestCase):
    def test_out_for_delivery_message_en(self):
        title, text = no.build_message("en", order_event("out_for_delivery"), ALL)
        self.assertIn("Lazada", title)
        self.assertIn("Bridge rectifier RS607", title)
        self.assertIn("out for delivery", text.lower())
        self.assertIn("1143392983396610", text)

    def test_no_message_for_disabled_event(self):
        self.assertIsNone(no.build_message("en", order_event("delivered"), ("out_for_delivery",)))

    def test_no_message_for_quiet_states(self):
        for state in ("ordered", "packed", "shipped", "in_transit", "returned"):
            self.assertIsNone(no.build_message("en", order_event(state), ALL), state)

    def test_source_failed_message(self):
        event = {"kind": "source_failed", "source": "shop@gmail.com", "error": "AUTHENTICATIONFAILED"}
        title, text = no.build_message("en", event, ALL)
        self.assertIn("shop@gmail.com", text)
        self.assertIn("AUTHENTICATIONFAILED", text)
        self.assertTrue(title)

    def test_stuck_message_and_several_items(self):
        title, text = no.build_message("de", dict(order_event("in_transit", items=("A", "B", "C")), kind="stuck", days=5), ALL)
        self.assertIn("A +2", title)
        self.assertIn("5", text)

    def test_every_language_has_every_text_and_unknown_falls_back_to_en(self):
        for lang in ("en", "de", "th", "id", "ms", "vi", "zh-Hans"):
            self.assertEqual(set(no.TEXTS[lang]), set(no.TEXTS["en"]), lang)
        self.assertEqual(no.build_message("fr", order_event("delivered"), ALL), no.build_message("en", order_event("delivered"), ALL))
        self.assertEqual(no.build_message("zh-Hant", order_event("delivered"), ALL), no.build_message("zh-Hans", order_event("delivered"), ALL))


if __name__ == "__main__":
    unittest.main()
