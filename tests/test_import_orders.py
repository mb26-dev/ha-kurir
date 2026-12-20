"""kurir.import_orders: existing orders from another tracker, by order number only."""

import unittest

from _loader import load

orders = load("const", "carriers", "orders")["orders"]


class ImportOrdersTest(unittest.TestCase):
    def test_import_payload(self):
        data = {"orders": [
            {"shop": "lazada", "order_number": "1143394774896610", "state": "in_transit",
             "items": ["Slow fuse 5x20", "Rs610 bridge"], "tracking_numbers": ["th65019g0qhe2h0"], "placed_at": "2026-12-17"},
            {"shop": "shopee", "order_number": "", "state": "shipped", "items": ["no number"]},
            {"shop": "amazon", "order_number": "123", "state": "shipped"},
            {"shop": "lazada", "order_number": "1111111111111111", "state": "teleported"},
        ]}
        ups = orders.updates_from_import(data, "2026-12-20T14:00:00+07:00")
        self.assertEqual(len(ups), 2)
        u = ups[0]
        self.assertEqual((u.shop, u.order_numbers, u.state, u.source), ("lazada", ["1143394774896610"], "in_transit", "import"))
        self.assertEqual([i.name for i in u.items], ["Slow fuse 5x20", "Rs610 bridge"])
        self.assertEqual(u.tracking_numbers, ["TH65019G0QHE2H0"])
        self.assertEqual(u.placed_at, "2026-12-17")
        self.assertEqual(ups[1].state, "")

    def test_import_into_book_keeps_forward_only(self):
        book = orders.OrderBook()
        for u in orders.updates_from_import({"orders": [{"shop": "lazada", "order_number": "1143394774896610", "state": "in_transit"}]}, "2026-12-20T14:00:00+07:00"):
            book.apply(u, "2026-12-20T14:00:00+07:00")
        for u in orders.updates_from_import({"orders": [{"shop": "lazada", "order_number": "1143394774896610", "state": "packed"}]}, "2026-12-20T15:00:00+07:00"):
            book.apply(u, "2026-12-20T15:00:00+07:00")
        self.assertEqual(book.orders["lazada:1143394774896610"].state, "in_transit")


if __name__ == "__main__":
    unittest.main()
