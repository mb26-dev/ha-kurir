"""Which parcels are asked how often (python3 -m unittest discover tests)."""

import unittest
from datetime import datetime, timedelta, timezone

from _loader import load

mods = load("const", "carriers", "orders", "polling")
carriers, orders, polling = mods["carriers"], mods["orders"], mods["polling"]
NOW = datetime(2026, 12, 28, 19, 0, tzinfo=timezone(timedelta(hours=7)))


def parcel(carrier, status, **more):
    return {"carrier": carrier, "track": {"status": status}, **more}


class TestFastPoll(unittest.TestCase):
    def test_only_aliexpress_parcels_with_the_driver(self):
        parcels = {
            "AP1": parcel("cainiao", "out_for_delivery"),
            "AP2": parcel("cainiao", "in_transit"),
            "AP3": parcel("cainiao", "delivered"),
            "AP4": parcel("cainiao", "failed_attempt"),
            "AP5": {"carrier": "cainiao", "track": None},
            "TH1": parcel("flash", "out_for_delivery"),
        }
        self.assertEqual(polling.fast_cainiao(parcels, [], 19), ["AP1", "AP4"])

    def test_the_mail_knows_it_first(self):
        # The mail says "out for delivery" while the courier data is still an hour old.
        parcels = {"AP2": parcel("cainiao", "in_transit"), "AP3": parcel("cainiao", "delivered")}
        order = orders.Order("aliexpress", "1", state="out_for_delivery", parcels=["AP2", "AP3", "864981934445"])
        self.assertEqual(polling.fast_cainiao(parcels, [order], 12), ["AP2"])

    def test_not_at_night(self):
        parcels = {"AP1": parcel("cainiao", "out_for_delivery")}
        self.assertEqual(polling.fast_cainiao(parcels, [], 6), [])
        self.assertEqual(polling.fast_cainiao(parcels, [], 22), [])
        self.assertEqual(polling.fast_cainiao(parcels, [], 7), ["AP1"])


class TestCoveredByApp(unittest.TestCase):
    def test_quota_is_not_used_overnight(self):
        # Last sync 18:05, first sync 07:05: 13 hours without the app every night.
        seen = (NOW - timedelta(hours=13)).isoformat()
        self.assertTrue(polling.covered_by_app({"app_seen": seen}, NOW))
        self.assertTrue(polling.covered_by_app({"imported_last": seen}, NOW))

    def test_fallback_when_the_app_is_silent(self):
        old = (NOW - timedelta(hours=21)).isoformat()
        self.assertFalse(polling.covered_by_app({"app_seen": old, "imported_last": old}, NOW))
        self.assertFalse(polling.covered_by_app({}, NOW))
        self.assertFalse(polling.covered_by_app({"app_seen": "x"}, NOW))


class TestDeliveredOrders(unittest.TestCase):
    def test_parcel_follows_its_orders(self):
        book = orders.OrderBook()
        for number, state, tns in (("1", "delivered", ["AP1", "864981934445"]), ("2", "delivered", ["TH1"]), ("3", "in_transit", ["TH1"])):
            book.orders[f"x:{number}"] = orders.Order("x", number, state=state, state_since=f"t{number}", parcels=tns)
        # TH1 also holds order 3, which has not arrived.
        self.assertEqual(book.delivered_parcels(), {"AP1": "t1", "864981934445": "t1"})


class TestSources(unittest.TestCase):
    def test_source_names_do_not_pile_up(self):
        def track(source, minute):
            return carriers.imported_track("T", "spx", [{"event": "Arrived at hub", "time": f"2026-12-28T10:{minute:02d}:00+07:00"}], source=source)

        merged = track("SPX", 0)
        for i in range(1, 9):
            merged = carriers.merge_tracks(merged, track("Kurir Companion" if i % 2 else "SPX", i))
        self.assertEqual(merged.source, "SPX + Kurir Companion")


if __name__ == "__main__":
    unittest.main()
