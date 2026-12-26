"""Order book: number-only matching, parcel links, partial cancels, stuck, storage roundtrip."""

import unittest

from _loader import load

orders = load("const", "carriers", "orders")["orders"]
OrderBook, OrderUpdate, OrderItem = orders.OrderBook, orders.OrderUpdate, orders.OrderItem

T0 = "2026-12-14T08:00:00+07:00"
T1 = "2026-12-15T08:00:00+07:00"
T2 = "2026-12-16T08:00:00+07:00"


def upd(**kw):
    base = {"shop": "lazada", "order_numbers": ["1134287220096610"], "source": "mail"}
    base.update(kw)
    return OrderUpdate(**base)


class OrderBookTest(unittest.TestCase):
    def test_new_order_only_with_number(self):
        book = OrderBook()
        changed = book.apply(upd(order_numbers=[], state="shipped", items=[OrderItem("Socks")]), T0)
        self.assertEqual(changed, [])
        self.assertEqual(book.orders, {})

    def test_shipping_before_confirmation(self):
        book = OrderBook()
        book.apply(upd(state="shipped", tracking_numbers=["TH65019FHSPF5H0"]), T1)
        book.apply(upd(state="ordered", placed_at=T0, items=[OrderItem("Nano box")]), T2)
        order = book.orders["lazada:1134287220096610"]
        self.assertEqual(order.state, "shipped")
        self.assertEqual(order.placed_at, T0)
        self.assertEqual([i.name for i in order.items], ["Nano box"])

    def test_two_order_numbers_one_mail(self):
        book = OrderBook()
        book.apply(upd(order_numbers=["1143392983396610", "1143394774896610"], state="shipped", tracking_numbers=["TH65019G0QHE2H0"]), T1)
        self.assertEqual(len(book.orders), 2)
        for order in book.orders.values():
            self.assertEqual(order.parcels, ["TH65019G0QHE2H0"])

    def test_parcel_links_and_lowest_state(self):
        book = OrderBook()
        book.apply(upd(state="shipped", tracking_numbers=["TH65019AAAAAAH0", "TH65019BBBBBBH0"]), T0)
        book.apply_parcel_state("TH65019AAAAAAH0", "in_transit", T1)
        book.apply_parcel_state("TH65019BBBBBBH0", "in_transit", T1)
        book.apply_parcel_state("TH65019AAAAAAH0", "delivered", T2)
        order = book.orders["lazada:1134287220096610"]
        self.assertEqual(order.state, "in_transit")
        self.assertEqual(order.closed_at, "")
        changed = book.apply_parcel_state("TH65019BBBBBBH0", "delivered", T2)
        self.assertEqual(order.state, "delivered")
        self.assertEqual(order.closed_at, T2)
        self.assertEqual(changed[0][1], "in_transit")

    def test_partial_cancel(self):
        book = OrderBook()
        book.apply(upd(items=[OrderItem("Fuse"), OrderItem("Mosfet")]), T0)
        book.apply(upd(cancelled_items=["Fuse"]), T1)
        order = book.orders["lazada:1134287220096610"]
        self.assertNotEqual(order.state, "cancelled")
        self.assertTrue(order.items[0].cancelled)
        book.apply(upd(cancelled_items=["Mosfet"]), T2)
        self.assertEqual(order.state, "cancelled")
        self.assertEqual(order.closed_at, T2)

    def test_whole_order_cancel(self):
        book = OrderBook()
        book.apply(upd(state="shipped", tracking_numbers=["TH65019G0QHE2H0"]), T0)
        book.apply(upd(state="cancelled"), T1)
        self.assertEqual(book.orders["lazada:1134287220096610"].state, "cancelled")

    def test_parcel_cannot_cancel(self):
        book = OrderBook()
        book.apply(upd(state="shipped", tracking_numbers=["TH65019G0QHE2H0"]), T0)
        book.apply_parcel_state("TH65019G0QHE2H0", "returned", T1)
        self.assertEqual(book.orders["lazada:1134287220096610"].state, "shipped")

    def test_sources_listed_once(self):
        book = OrderBook()
        for t in (T0, T1, T2):
            book.apply(upd(state="shipped", time=t), t)
        book.apply(upd(source="companion", state="in_transit"), T2)
        self.assertEqual(book.orders["lazada:1134287220096610"].sources, ["mail", "companion"])

    def test_stuck(self):
        book = OrderBook()
        book.apply(upd(state="shipped"), "2026-12-01T08:00:00+07:00")
        order = book.orders["lazada:1134287220096610"]
        self.assertFalse(book.stuck(order, "2026-12-04T08:00:00+07:00"))
        self.assertTrue(book.stuck(order, "2026-12-06T08:00:00+07:00"))
        book.apply(upd(shop="aliexpress", order_numbers=["3078441496086831"], state="shipped"), "2026-12-01T08:00:00+07:00")
        ali = book.orders["aliexpress:3078441496086831"]
        self.assertFalse(book.stuck(ali, "2026-12-10T08:00:00+07:00"))
        self.assertTrue(book.stuck(ali, "2026-12-12T08:00:00+07:00"))

    def test_final_orders_are_never_stuck(self):
        book = OrderBook()
        book.apply(upd(state="delivered"), "2026-12-01T08:00:00+07:00")
        self.assertFalse(book.stuck(book.orders["lazada:1134287220096610"], "2026-12-30T08:00:00+07:00"))

    def test_open_tracking_numbers(self):
        book = OrderBook()
        book.apply(upd(state="shipped", tracking_numbers=["th65019g0qhe2h0"]), T0)
        self.assertEqual(book.open_tracking_numbers(), ["TH65019G0QHE2H0"])

    def test_roundtrip(self):
        book = OrderBook()
        book.apply(upd(state="shipped", items=[OrderItem("Socks", "ถุงเท้า")], tracking_numbers=["TH65019FCPGW8H0"]), T0)
        again = OrderBook.from_dict(book.as_dict())
        self.assertEqual(again.as_dict(), book.as_dict())


class RobustnessTest(unittest.TestCase):
    def test_time_without_zone_never_breaks_the_stuck_check(self):
        book = OrderBook()
        book.apply(upd(state="in_transit", source="companion", time="2026-12-14T11:41:00"), T0)
        order = book.orders["lazada:1134287220096610"]
        self.assertFalse(book.stuck(order, T1))
        self.assertTrue(book.stuck(order, "2026-12-19T08:00:00+07:00"))
        order.state, order.closed_at = "delivered", "2026-12-14T11:41:00"
        self.assertEqual(len(orders.order_rows(book, {}, T1, 3, None)), 1)
        self.assertEqual(orders.order_rows(book, {}, "2026-12-19T08:00:00+07:00", 3, None), [])

    def test_app_names_never_add_to_the_items_of_a_mail(self):
        book = OrderBook()
        book.apply(upd(state="ordered", items=[OrderItem("Gap Cover Plate")]), T0)
        book.apply(upd(state="in_transit", source="companion", items=[OrderItem("Abb 6-Slot Gap Cover Plate, Model Tz-Bp6")]), T1)
        self.assertEqual([i.name for i in book.orders["lazada:1134287220096610"].items], ["Gap Cover Plate"])

    def test_stored_card_texts_are_no_item_names(self):
        def order(number, tn, *names):
            return {"shop": "lazada", "order_number": number, "parcels": [tn], "items": [{"name": n} for n in names]}
        data = orders.migrate_store({
            "parcels": {"A": {"name": "25 Dec-25 Dec [Flash TH TAP] will attempt to deliver"}, "B": {"name": "Product: Lamp"}, "C": {"name": "Mine"}},
            "order_book": {"parcel_states": {}, "orders": {
                "lazada:1": order("1", "A", "O-Ring", "25 Dec-25 Dec [Flash TH TAP] will attempt to deliver"),
                "lazada:2": order("2", "B", "Product: Lamp"),
            }},
        })
        book = OrderBook.from_dict(data["order_book"])
        self.assertEqual([i.name for i in book.orders["lazada:1"].items], ["O-Ring"])
        self.assertEqual([i.name for i in book.orders["lazada:2"].items], ["Lamp"])
        self.assertEqual({k: v["name"] for k, v in data["parcels"].items()}, {"A": "O-Ring", "B": "Lamp", "C": "Mine"})


class FalseDeliveredTest(unittest.TestCase):
    def test_stored_false_delivery_is_taken_back(self):
        def track(event):
            return {"status": "delivered", "event": event, "delivered_at": "x", "source": "Kurir Companion", "events": [{"event": event, "time": "2026-12-26T11:20:00+07:00"}]}

        def order(tn):
            return {"shop": "shopee", "order_number": tn, "state": "delivered", "closed_at": "2026-12-26T11:20:00+07:00", "parcels": [tn], "items": []}

        data = orders.migrate_store({
            "parcels": {"A": {"name": "a", "track": track("Parcel is in the process of being delivered")}, "B": {"name": "b", "track": track("Parcel has been delivered")}},
            "order_book": {"orders": {"shopee:A": order("A"), "shopee:B": order("B")}, "parcel_states": {"A": "delivered", "B": "delivered"}},
        })
        self.assertEqual([data["parcels"][k]["track"]["status"] for k in "AB"], ["out_for_delivery", "delivered"])
        self.assertEqual(data["parcels"]["A"]["track"]["delivered_at"], "")
        book = data["order_book"]
        self.assertEqual([book["orders"][f"shopee:{k}"]["state"] for k in "AB"], ["out_for_delivery", "delivered"])
        self.assertEqual(book["orders"]["shopee:A"]["closed_at"], "")
        self.assertEqual(book["parcel_states"], {"A": "out_for_delivery", "B": "delivered"})


if __name__ == "__main__":
    unittest.main()


class ItemRenameTest(unittest.TestCase):
    def test_translated_name_replaces_original_instead_of_duplicate(self):
        book = OrderBook()
        book.apply(upd(state="ordered", items=[OrderItem(name="ถุงเท้า", name_original="ถุงเท้า")]), T0)
        book.apply(upd(state="shipped", items=[OrderItem(name="Ankle socks", name_original="ถุงเท้า")]), T1)
        order = book.orders["lazada:1134287220096610"]
        self.assertEqual([(i.name, i.name_original) for i in order.items], [("Ankle socks", "ถุงเท้า")])

    def test_same_item_again_is_not_duplicated(self):
        book = OrderBook()
        book.apply(upd(state="ordered", items=[OrderItem(name="Ankle socks", name_original="ถุงเท้า")]), T0)
        book.apply(upd(state="shipped", items=[OrderItem(name="ถุงเท้า", name_original="ถุงเท้า")]), T1)
        order = book.orders["lazada:1134287220096610"]
        self.assertEqual([i.name for i in order.items], ["Ankle socks"])


class ImportedItemsTest(unittest.TestCase):
    def test_shop_items_replace_imported_names(self):
        book = OrderBook()
        book.apply(upd(state="in_transit", source="import", items=[OrderItem(name="Slow fuse", name_original="Slow fuse")]), T0)
        book.apply(upd(state="in_transit", source="mail", items=[OrderItem(name="Slow Acting Fuse 5X20Mm T2A", name_original="Slow Acting Fuse 5X20Mm T2A"),
                                                                 OrderItem(name="Rs610 Diode Bridge", name_original="Rs610 Diode Bridge")]), T1)
        order = book.orders["lazada:1134287220096610"]
        self.assertEqual([i.name for i in order.items], ["Slow Acting Fuse 5X20Mm T2A", "Rs610 Diode Bridge"])

    def test_imported_names_stay_without_shop_items(self):
        book = OrderBook()
        book.apply(upd(state="in_transit", source="import", items=[OrderItem(name="Slow fuse")]), T0)
        book.apply(upd(state="delivered", source="mail"), T1)
        self.assertEqual([i.name for i in book.orders["lazada:1134287220096610"].items], ["Slow fuse"])


class RemoveOrderTest(unittest.TestCase):
    def test_remove_forgets_only_that_order(self):
        book = OrderBook()
        book.apply(upd(shop="aliexpress", order_numbers=["3078441496086831"], state="ordered"), T0)
        book.apply(upd(shop="aliexpress", order_numbers=["3078441496026831"], state="shipped"), T0)
        self.assertTrue(book.remove("aliexpress", " 3078441496086831 "))
        self.assertEqual([o.order_number for o in book.orders.values()], ["3078441496026831"])
        self.assertFalse(book.remove("aliexpress", "3078441496086831"))


class TrackingOnlyUpdateTest(unittest.TestCase):
    """AliExpress names only the package in its mails ("Package 864978378784 is out for delivery")."""

    def _book(self):
        book = OrderBook()
        for number in ("3078441496026831", "3078441496046831"):
            book.apply(upd(shop="aliexpress", order_numbers=[number], state="in_transit", source="import",
                           tracking_numbers=["864978378784"]), T0)
        book.apply(upd(shop="aliexpress", order_numbers=["3078330114566831"], state="in_transit", source="import",
                       tracking_numbers=["864975218811"]), T0)
        return book

    def test_package_mail_moves_every_order_of_that_parcel(self):
        book = self._book()
        changed = book.apply(upd(shop="aliexpress", order_numbers=[], state="out_for_delivery", source="mail",
                                 tracking_numbers=["864978378784"]), T1)
        self.assertEqual(sorted(o.order_number for o, _ in changed), ["3078441496026831", "3078441496046831"])
        self.assertEqual(book.orders["aliexpress:3078330114566831"].state, "in_transit")

    def test_unknown_package_creates_nothing(self):
        book = self._book()
        self.assertEqual(book.apply(upd(shop="aliexpress", order_numbers=[], state="delivered", source="mail",
                                        tracking_numbers=["999999999999"]), T1), [])
        self.assertEqual(len(book.orders), 3)
