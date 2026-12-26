"""Companion app results and shop pushes become order updates - by numbers only."""

import json
import pathlib
import unittest

from _loader import load

mods = load("const", "carriers", "orders", "mailtext", "mailparse", "companion")
comp = mods["companion"]
FIX = pathlib.Path(__file__).resolve().parent / "fixtures" / "companion"
NOW = "2026-12-20T13:10:00+07:00"


def fixture(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class TrackingTextTest(unittest.TestCase):
    def test_lazada_delivery_detail(self):
        text = fixture("lazada_in_transit_20261220.json")["orders"][1]["tracking_text"]
        parsed = comp.parse_tracking_text(text, NOW)
        self.assertEqual(parsed["state"], "in_transit")
        self.assertEqual(parsed["tracking_number"], "TH65019G0QHE2H0")
        first = parsed["events"][0]
        self.assertEqual(first["time"], "2026-12-20T09:15:00")
        self.assertTrue(first["event"].startswith("Package has arrived at the delivery facility"))
        self.assertEqual(parsed["events"][1]["location"], "บางเสาธง")
        self.assertEqual(parsed["events"][-1]["event"], "Order received")
        self.assertEqual(parsed["events"][-1]["time"], "2026-12-17T14:32:00")

    def test_year_rollover(self):
        parsed = comp.parse_tracking_text("Delivery Detail\nIn Transit\nPicked up\n30 Dec 10:00", "2027-01-02T08:00:00+07:00")
        self.assertEqual(parsed["events"][0]["time"], "2026-12-30T10:00:00")

    def test_delivered_and_out_for_delivery(self):
        self.assertEqual(comp.parse_tracking_text("Delivery Detail\nDelivered\nPackage delivered!\n16 Dec 14:00", NOW)["state"], "delivered")
        self.assertEqual(comp.parse_tracking_text("Delivery Detail\nIn Transit\nYour parcel is out for delivery\n20 Dec 08:00", NOW)["state"], "out_for_delivery")
        self.assertEqual(comp.parse_tracking_text("รายละเอียดการจัดส่ง\nจัดส่งสำเร็จ\n16 Dec 14:00", NOW)["state"], "delivered")


class CompanionPayloadTest(unittest.TestCase):
    def test_companion_payload_to_updates(self):
        data = fixture("lazada_in_transit_20261220.json")
        data["orders"][1]["order_number"] = "1143394774896610"
        updates, parcels = comp.companion_to_updates(data, NOW)
        self.assertEqual(len(updates), 1)
        u = updates[0]
        self.assertEqual((u.shop, u.order_numbers, u.state, u.source), ("lazada", ["1143394774896610"], "in_transit", "companion"))
        self.assertEqual(u.tracking_numbers, ["TH65019G0QHE2H0"])
        self.assertEqual({p["tracking_number"] for p in parcels}, {"TH65019FRMB77H0", "TH65019G0QHE2H0"})
        p = next(p for p in parcels if p["tracking_number"] == "TH65019G0QHE2H0")
        self.assertEqual(p["status"], "in_transit")
        self.assertGreater(len(p["events"]), 5)

    def test_missing_order_number_creates_no_order(self):
        updates, parcels = comp.companion_to_updates(fixture("lazada_in_transit_20261220.json"), NOW)
        self.assertEqual(updates, [])
        self.assertEqual(len(parcels), 2)

    def test_order_number_read_from_detail_text(self):
        data = {"shop": "lazada", "orders": [{"detail_text": "Order No. 1134316430596610\nPlaced on 14 Dec", "tracking_numbers": []}]}
        updates, _ = comp.companion_to_updates(data, NOW)
        self.assertEqual(updates[0].order_numbers, ["1134316430596610"])

    def test_cancelled_closed_items(self):
        data = {"shop": "lazada", "orders": [], "closed_items": [{"open_item": "RS607 #TN:TH1", "order_number": "1143392983396610", "state": "cancelled"}]}
        updates, _ = comp.companion_to_updates(data, NOW)
        self.assertEqual((updates[0].order_numbers, updates[0].state), (["1143392983396610"], "cancelled"))

    def test_failed_sync_gives_nothing(self):
        self.assertEqual(comp.companion_to_updates({"shop": "lazada", "ok": False, "error": "x"}, NOW), ([], []))


class PushTest(unittest.TestCase):
    known = {"TH65019FGMGW6H0": "tracking", "1143392983396610": "order"}

    def test_push_without_number_ignored(self):
        self.assertIsNone(comp.push_to_update("lazada", "ส่งพัสดุเรียบร้อยแล้ว!", "พัสดุของคุณถูกจัดส่งแล้ว", self.known, NOW))

    def test_push_with_tracking_number(self):
        u = comp.push_to_update("lazada", "Delivery Status Update", "Parcel TH65019FGMGW6H0 has been delivered", self.known, NOW)
        self.assertEqual((u.tracking_numbers, u.state, u.order_numbers, u.source), (["TH65019FGMGW6H0"], "delivered", [], "push"))

    def test_push_with_unknown_number_ignored(self):
        self.assertIsNone(comp.push_to_update("lazada", "Update", "Parcel TH99999999999H0 delivered", self.known, NOW))

    def test_push_with_order_number_and_no_status_ignored(self):
        self.assertIsNone(comp.push_to_update("lazada", "Rate your order", "Order 1143392983396610", self.known, NOW))


class OpenItemsTest(unittest.TestCase):
    def test_open_items_carry_numbers(self):
        book = mods["orders"].OrderBook()
        o = mods["orders"]
        book.apply(o.OrderUpdate(shop="lazada", order_numbers=["1143394774896610"], state="shipped", source="mail",
                                 items=[o.OrderItem(name="Slow fuse 5x20")], tracking_numbers=["TH65019G0QHE2H0"]), NOW)
        book.apply(o.OrderUpdate(shop="lazada", order_numbers=["1111111111111111"], state="delivered", source="mail",
                                 items=[o.OrderItem(name="Done")]), NOW)
        book.apply(o.OrderUpdate(shop="shopee", order_numbers=["#2512190000ABCDE"], state="ordered", source="mail",
                                 items=[o.OrderItem(name="Cable")]), NOW)
        self.assertEqual(comp.open_items(book, "lazada"), ["Slow fuse 5x20 #ON:1143394774896610 #TN:TH65019G0QHE2H0"])
        self.assertEqual(comp.open_items(book, "shopee"), ["Cable #ON:#2512190000ABCDE"])


class LazadaOrderNumbersTest(unittest.TestCase):
    """Real app data of 25 Dec 2026: every detail carries the order number."""

    NOW = "2026-12-25T12:49:04+07:00"

    def setUp(self):
        self.updates, _ = comp.companion_to_updates(fixture("lazada_order_numbers_20261225.json"), self.NOW)
        self.by_number = {u.order_numbers[0]: u for u in self.updates}

    def test_every_order_gets_its_state(self):
        self.assertEqual(
            {n: u.state for n, u in self.by_number.items()},
            {
                "1144180592896610": "out_for_delivery",
                "1144415573096610": "packed",
                "1144424107096610": "in_transit",
                "1143874713796610": "in_transit",
            },
        )

    def test_times_carry_a_time_zone(self):
        self.assertEqual(self.by_number["1144180592896610"].time, "2026-12-25T11:41:00+07:00")
        self.assertEqual(self.by_number["1143874713796610"].time, self.NOW)

    def test_names_are_the_product_only(self):
        self.assertEqual(
            self.by_number["1144180592896610"].items[0].name,
            "O-Ring O-Ring Nbr 2.3 X 25.2-30 (5 Pieces) for Use in Various Applications",
        )
        self.assertEqual(comp.card_item("25 Dec-25 Dec Package is being sorted and will soon head on.Get by 28 Dec | "), "")

    def test_seller_delivery_is_on_its_way_and_not_stuck(self):
        o = mods["orders"]
        book = o.OrderBook()
        book.apply(o.OrderUpdate(shop="lazada", order_numbers=["1143874713796610"], state="ordered", source="mail",
                                 time="2026-12-20T17:50:45+08:00", items=[o.OrderItem(name="Lamp socket")]), self.NOW)
        order = book.orders["lazada:1143874713796610"]
        self.assertTrue(book.stuck(order, self.NOW))
        for u in self.updates:
            book.apply(u, self.NOW)
        self.assertEqual(order.state, "in_transit")
        self.assertFalse(book.stuck(order, self.NOW))

    def test_seller_delivery_without_a_status_counts_as_shipped(self):
        data = {"shop": "lazada", "orders": [{"order_number": "1143874713796610", "list_entry": "",
                "detail_text": "Seller handles the delivery for your order. Contact seller for more delivery details."}]}
        self.assertEqual(comp.companion_to_updates(data, self.NOW)[0][0].state, "shipped")


class ShopeeTimelineTest(unittest.TestCase):
    """Shopee's tracking page: date, time and message on lines of their own, newest first."""

    NOW = "2026-12-26T11:10:12+07:00"

    def setUp(self):
        self.updates, self.parcels = comp.companion_to_updates(fixture("shopee_tracking_20261226.json"), self.NOW)

    def test_states_and_times(self):
        self.assertEqual(
            [(u.order_numbers[0], u.state, u.time) for u in self.updates],
            [
                ("261224QVS5AF18", "in_transit", "2026-12-26T06:10:00+07:00"),
                ("261224QV2YT1WT", "shipped", "2026-12-25T17:30:00+07:00"),
                ("261224QV00000A", "packed", "2026-12-26T10:34:00+07:00"),
                ("261224QV00000B", "ordered", "2026-12-24T21:07:00+07:00"),
            ],
        )

    def test_timeline_has_no_doubles_and_no_ads(self):
        events = self.parcels[0]["events"]
        self.assertEqual(len(events), 6)
        self.assertEqual(events[-1], {"time": "2026-12-24T21:19:00", "event": "Order is placed", "location": ""})

    def test_yesterday(self):
        self.assertEqual(self.parcels[2]["events"][1]["time"], "2026-12-25T21:07:00")

    def test_status_of_the_card_without_opening_it(self):
        data = {"shop": "shopee", "orders": [{"order_number": "261224QV2YT1WT", "list_entry": "", "list_status": "Delivered"}]}
        self.assertEqual(comp.companion_to_updates(data, self.NOW)[0][0].state, "delivered")


class DeliveredWordingTest(unittest.TestCase):
    """Only a text that says so means delivered; the word alone does not."""

    YES = ("Delivered", "DELIVERED", "Package delivered!", "Parcel has been delivered", "Order #1 delivered", "Delivered to receiver",
           "Your order #1133901259996610 has been fully delivered with details as below", "The shipment has been successfully delivered",
           "Parcel TH65019FGMGW6H0 has been delivered", "Your parcel was delivered at 10:12", "Item delivered successfully")
    NO = ("Parcel is in the process of being delivered", "Parcel is being delivered", "Parcel will be delivered today",
          "Package has arrived at the delivery facility and will be delivered to you soon!", "Parcel has not been delivered",
          "Your parcel could not be delivered", "Parcel to be delivered by tomorrow", "Delivered by 26 Dec", "Parcel not yet delivered",
          "Your parcel is about to be delivered successfully")

    def test_wording(self):
        carriers = mods["carriers"]
        for text in self.YES:
            self.assertEqual(comp.classify(text), "delivered", text)
            self.assertEqual(carriers.status_from_text(text), "delivered", text)
        for text in self.NO:
            self.assertNotEqual(comp.classify(text), "delivered", text)
            self.assertNotEqual(carriers.status_from_text(text), "delivered", text)

    def test_being_delivered_is_out_for_delivery(self):
        for text in self.NO[:2]:
            self.assertEqual(comp.classify(text), "out_for_delivery")
            self.assertEqual(mods["carriers"].status_from_text(text), "out_for_delivery")

    def test_status_line_of_the_shopee_page_wins(self):
        page = "{}\nEstimated delivery date: 26 Dec\nShipped\nOut for Delivery\nDelivered\nWB635510782TH 0\n26 Dec\n11:20\n{}\n23 Dec\n20:55\nOrder is placed"
        now = "2026-12-26T11:27:21+07:00"

        def state(header, event):
            return comp.parse_tracking_text(page.format(header, event), now)["state"]

        self.assertEqual(state("Out for Delivery", "Parcel is in the process of being delivered"), "out_for_delivery")
        self.assertEqual(state("Out for Delivery", "Parcel has been delivered"), "out_for_delivery")
        self.assertEqual(state("Out for Delivery", "Some new wording"), "out_for_delivery")
        self.assertEqual(state("Out for Delivery", "The delivery was unsuccessful"), "failed_attempt")
        self.assertEqual(state("Shipped", "Parcel has been delivered"), "in_transit")
        self.assertEqual(state("Delivered", "Parcel handed to recipient"), "delivered")


if __name__ == "__main__":
    unittest.main()


class SyncCommandTest(unittest.TestCase):
    """New orders are found only when the app reads the whole list, not just the known open ones."""

    def test_no_open_orders_and_no_discovery_sends_nothing(self):
        self.assertIsNone(comp.sync_command("shopee", [], False, "20261220214200"))

    def test_open_orders_only_their_cards(self):
        cmd = comp.sync_command("lazada", ["Cable #ON:1"], False, "20261220214200")
        self.assertEqual(cmd, {"command": "sync_lazada", "request_id": "kurir-lazada-20261220214200", "open_items": ["Cable #ON:1"]})

    def test_discovery_reads_every_card_even_with_open_orders(self):
        base = {"command": "sync_shopee", "request_id": "kurir-shopee-20261220214200", "details": True}
        self.assertEqual(comp.sync_command("shopee", [], True, "20261220214200"), base)
        self.assertEqual(comp.sync_command("shopee", ["Cable #ON:1"], True, "20261220214200"), {**base, "known_items": ["Cable #ON:1"]})

    def test_discovery_hours_spread_over_the_day(self):
        self.assertTrue(all(h in comp.SYNC_HOURS_ALL for h in comp.DISCOVER_HOURS))
        self.assertGreaterEqual(len(comp.DISCOVER_HOURS), 4)


class ToShipTest(unittest.TestCase):
    """A new Shopee order sits in 'To Ship': it must get its product name and count as ordered."""

    ENTRY = {
        "list_tab": "To Ship",
        "list_entry": "ESP32 Store | Mall | เคส ESP32-C6 จอ 1.47 นิ้ว Waveshare งานพิมพ์ 3D | Variation: Black | x1 | ฿189 | ฿159 | To ship | Order Total: ฿179",
        "detail_text": "To ship\nSeller is preparing your parcel\nOrder ID 261220ABCD1234",
        "tracking_numbers": [],
    }

    def test_new_order_gets_name_and_state(self):
        updates, parcels = comp.companion_to_updates({"shop": "shopee", "orders": [dict(self.ENTRY)]}, NOW)
        u = updates[0]
        self.assertEqual(u.order_numbers, ["261220ABCD1234"])
        self.assertEqual(u.state, "ordered")
        self.assertEqual([i.name for i in u.items], ["เคส ESP32-C6 จอ 1.47 นิ้ว Waveshare งานพิมพ์ 3D"])
        self.assertEqual(parcels, [])

    def test_card_item_skips_prices_quantities_and_labels(self):
        self.assertEqual(comp.card_item("Shop | Mall | x2 | ฿99 | To receive | Order Total: ฿99"), "")


class PushSyncTest(unittest.TestCase):
    """Only order pushes start a sync, and never at night (the app wakes the tablet for it)."""

    ORDER = comp.OrderUpdate(shop="shopee", order_numbers=["261220DSCAWYUV"], state="shipped", source="push", time=NOW)
    PARCEL = comp.OrderUpdate(shop="shopee", state="out_for_delivery", source="push", time=NOW, tracking_numbers=["TH123"])

    def test_ad_push_starts_no_sync(self):
        self.assertEqual(comp.push_sync(None, "คูปองส่วนลดสูงสุด 10,000.-* เก็บแล้วช้อปเลย", 20), (False, False))

    def test_known_order_push_starts_short_sync(self):
        self.assertEqual(comp.push_sync(self.ORDER, "Your order 261220DSCAWYUV has been shipped", 10), (True, False))

    def test_unknown_order_push_starts_full_sync(self):
        self.assertEqual(comp.push_sync(None, "Payment confirmed for order 261222ABCDEFGH", 10), (True, True))

    def test_no_sync_at_night(self):
        for hour in (19, 20, 22, 23, 0, 3, 6):
            self.assertEqual(comp.push_sync(self.ORDER, "shipped", hour), (False, False))

    def test_parcel_push_starts_short_sync(self):
        self.assertEqual(comp.push_sync(self.PARCEL, "Parcel TH123 is out for delivery", 9), (True, False))


class PushSyncWordsTest(unittest.TestCase):
    def test_long_words_are_no_order_number(self):
        self.assertEqual(comp.push_sync(None, "CONGRATULATIONS! MEGASALEWEEKEND starts now", 12), (False, False))


class SyncWindowTest(unittest.TestCase):
    def test_last_sync_hour_is_18(self):
        self.assertEqual(max(comp.SYNC_HOURS_ALL), 18)
        self.assertIn(18, comp.DISCOVER_HOURS)
        self.assertTrue(all(7 <= h <= 18 for h in comp.DISCOVER_HOURS))
