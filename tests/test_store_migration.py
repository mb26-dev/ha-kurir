"""Stored data from Kurir 0.x gets an empty order book."""

import unittest

from _loader import load

orders = load("const", "carriers", "orders")["orders"]


class MigrationTest(unittest.TestCase):
    def test_migrate_v1_adds_orders(self):
        old = {"parcels": {"TH1": {"tracking_number": "TH1"}}, "etrackings_usage": {"month": "", "count": 3}}
        new = orders.migrate_store(old)
        self.assertEqual(new["version"], 2)
        self.assertEqual(new["order_book"], {"orders": {}, "parcel_states": {}})
        self.assertEqual(new["parcels"]["TH1"]["tracking_number"], "TH1")
        self.assertEqual(new["etrackings_usage"]["count"], 3)

    def test_migrate_is_idempotent(self):
        book = {"orders": {"lazada:1": {"shop": "lazada", "order_number": "1"}}, "parcel_states": {}}
        data = {"version": 2, "parcels": {}, "order_book": book}
        self.assertEqual(orders.migrate_store(data)["order_book"], book)

    def test_migrate_empty(self):
        self.assertEqual(orders.migrate_store(None)["parcels"], {})


if __name__ == "__main__":
    unittest.main()
