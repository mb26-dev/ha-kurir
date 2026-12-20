"""Rows of the orders sensor: open orders, recently closed ones, stuck flag, parcel details."""

import unittest

from _loader import load

orders = load("const", "carriers", "orders")["orders"]
NOW = "2026-12-20T12:00:00+07:00"


def book_with(*specs):
    book = orders.OrderBook()
    for shop, number, state, when, tns in specs:
        item = orders.OrderItem(name=f"Item {number}", name_original=f"Item {number}")
        book.apply(
            orders.OrderUpdate(shop=shop, order_numbers=[number], state=state, source="mail", time=when,
                               items=[item], tracking_numbers=list(tns)),
            when,
        )
    return book


class OrderRowsTest(unittest.TestCase):
    def test_open_and_recent_closed_only(self):
        book = book_with(
            ("lazada", "111111111111111", "shipped", "2026-12-19T10:00:00+07:00", ["TH1"]),
            ("shopee", "#2512190000ABCDE", "delivered", "2026-12-18T10:00:00+07:00", []),
            ("aliexpress", "8000000000000001", "delivered", "2026-12-01T10:00:00+07:00", []),
        )
        rows = orders.order_rows(book, {}, NOW, keep_days=3, stuck_days=None)
        self.assertEqual([r["order_number"] for r in rows], ["111111111111111", "#2512190000ABCDE"])
        self.assertEqual(rows[0]["items"], ["Item 111111111111111"])

    def test_keep_zero_keeps_all_closed(self):
        book = book_with(("aliexpress", "8000000000000001", "delivered", "2026-12-01T10:00:00+07:00", []))
        self.assertEqual(len(orders.order_rows(book, {}, NOW, keep_days=0, stuck_days=None)), 1)

    def test_parcel_details_and_stuck(self):
        book = book_with(("lazada", "111111111111111", "shipped", "2026-12-10T10:00:00+07:00", ["TH1"]))
        tracks = {"TH1": {"status": "in_transit", "event": "Arrived at hub", "time": "2026-12-11T09:00:00+07:00",
                          "events": [{"event": f"e{i}"} for i in range(12)]}}
        row = orders.order_rows(book, tracks, NOW, keep_days=3, stuck_days=None)[0]
        self.assertTrue(row["stuck"])
        self.assertEqual(row["parcels"][0]["tracking_number"], "TH1")
        self.assertEqual(row["parcels"][0]["status"], "in_transit")
        self.assertEqual(len(row["parcels"][0]["events"]), 8)
        self.assertFalse(orders.order_rows(book, tracks, NOW, keep_days=3, stuck_days={"lazada": 30})[0]["stuck"])

    def test_urgent_first(self):
        book = book_with(
            ("lazada", "111111111111111", "shipped", "2026-12-19T10:00:00+07:00", []),
            ("lazada", "222222222222222", "out_for_delivery", "2026-12-18T10:00:00+07:00", []),
        )
        rows = orders.order_rows(book, {}, NOW, keep_days=3, stuck_days=None)
        self.assertEqual(rows[0]["order_number"], "222222222222222")

    def test_cancelled_items_hidden(self):
        book = book_with(("lazada", "111111111111111", "shipped", "2026-12-19T10:00:00+07:00", []))
        book.orders["lazada:111111111111111"].items.append(orders.OrderItem(name="Gone", name_original="Gone", cancelled=True))
        self.assertEqual(orders.order_rows(book, {}, NOW, 3, None)[0]["items"], ["Item 111111111111111"])


if __name__ == "__main__":
    unittest.main()


class RowSourceTest(unittest.TestCase):
    def test_rows_carry_state_source(self):
        book = book_with(("lazada", "111111111111111", "delivered", "2026-12-20T10:00:00+07:00", []))
        self.assertEqual(orders.order_rows(book, {}, NOW, 3, None)[0]["source"], "mail")
