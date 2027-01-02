"""A courier who cannot collect a parcel from the seller is no failed delivery (TH270000000001A, 2 Jan 2027)."""

import unittest

from _loader import load

mods = load("const", "carriers", "orders", "companion")
carriers, orders, comp = mods["carriers"], mods["orders"], mods["companion"]

RECORDS = [  # newest first, as the courier sent them
    ("F430", "Arrived at First Mile Hub", "Parcel has arrived at first mile hub", 5, "In transit", 1798886798),
    ("F100", "Pickup From Domestic Seller", "Parcel has been picked up by courier", 5, "In transit", 1798884162),
    ("F004", "Courier assigned", "The driver is picking up your parcel", 1, "Preparing to ship", 1798883089),
    ("F001", "Unsuccessful Pickup Attempt", "Pickup attempt was unsuccessful:พัสดุไม่พร้อมสำหรับการจัดส่ง", 1, "Preparing to ship", 1798872220),
    ("F004", "Courier assigned", "The driver is picking up your parcel", 1, "Preparing to ship", 1798858936),
    ("F000", "Manifested", "Sender is preparing to ship your parcel", 1, "Preparing to ship", 1798858935),
]
TN = "TH270000000001A"
T1406 = "2027-01-02T14:06:12+07:00"


def spx(first):
    rows = [
        {"tracking_code": c, "tracking_name": n, "buyer_description": d, "milestone_code": m, "milestone_name": mn, "actual_time": t, "display_flag": 1}
        for c, n, d, m, mn, t in RECORDS[first:]
    ]
    return carriers.parse_spx(TN, {"retcode": 0, "data": {"sls_tracking_info": {"records": rows}}})


def book(state="failed_attempt", since=T1406, tns=(TN,), source="courier"):
    b = orders.OrderBook()
    b.apply(orders.OrderUpdate(shop="shopee", order_numbers=["O"], state="ordered", source="mail", time=since, tracking_numbers=list(tns)), since)
    o = b.orders["shopee:O"]
    o.state, o.state_since, o.state_source = state, since, source
    return b, o


class FailedPickupTest(unittest.TestCase):
    def test_spx(self):
        res = spx(3)
        self.assertEqual((res.status, res.event), ("packed", "Pickup attempt failed"))
        self.assertEqual(spx(1).status, "in_transit")
        self.assertEqual(spx(0).event, "Arrived at hub")
        self.assertNotIn("Delivery attempt failed", [e.event for e in spx(0).events])

    def test_a_real_failed_delivery_still_counts(self):
        rows = [{"tracking_code": "F650", "tracking_name": "Delivery Attempt Failed", "buyer_description": "Delivery was unsuccessful", "milestone_code": 6, "milestone_name": "Out for delivery", "actual_time": 1798886798, "display_flag": 1}]
        res = carriers.parse_spx(TN, {"retcode": 0, "data": {"sls_tracking_info": {"records": rows}}})
        self.assertEqual(res.status, "failed_attempt")
        self.assertEqual(carriers.status_from_text("Delivery attempt failed"), "failed_attempt")
        # The customer did not come to the pickup point: that is about the delivery.
        self.assertEqual(carriers.status_from_text("Delivery failed, parcel waits at the pickup point"), "failed_attempt")

    def test_texts_of_other_sources(self):
        for text in ("Pickup attempt was unsuccessful", "Unsuccessful Pickup Attempt", "Failed to pick up the parcel from seller", "Pick-up failed"):
            self.assertEqual(carriers.status_from_text(text), "packed", text)
            self.assertNotIn(comp.classify(text), ("failed_attempt", "out_for_delivery"), text)
            self.assertNotEqual(comp._event_state(text), "failed_attempt", text)

    def test_cainiao_failures_before_the_delivery(self):
        def one(code, text):
            return carriers.parse_cainiao({"success": True, "module": [{"mailNo": "AP1", "status": "DELIVERING", "detailList": [{"actionCode": code, "standerdDesc": text, "time": 1798886798000}]}]})["AP1"]
        self.assertEqual((one("PU_PICKUP_FAILURE", "Pickup failed").status, one("PU_PICKUP_FAILURE", "x").event), ("packed", "Pickup attempt failed"))
        self.assertEqual(one("CC_IM_FAILURE", "Customs clearance failed").status, "in_transit")
        self.assertEqual(one("GTMS_STA_SIGNED_FAILURE", "Delivery failed").status, "failed_attempt")

    def test_etrackings(self):
        def one(text):
            return carriers.parse_etrackings("TH1", "flash", {"data": {"status": "ON_PROBLEM", "timelines": [{"details": [{"dateTime": "2027-01-02T10:00:00+07:00", "description": text, "status": "ON_PROBLEM"}]}]}})
        self.assertEqual(one("Pickup attempt failed").status, "packed")
        self.assertEqual(one("Unable to deliver").status, "failed_attempt")


class StepBackTest(unittest.TestCase):
    """A newer scan at a hub ends "out for delivery" and "attempt failed"."""

    SCAN = ("2027-01-02T10:02:42+00:00", "Handed to courier by seller")

    def check(self, state, scan=SCAN, **kw):
        b, o = book(state, **kw)
        for tn in o.parcels:
            b.parcel_states.setdefault(tn, "in_transit")
        b.parcel_states.update(kw.pop("states", {}))
        return o, b.recheck({TN: scan}, "2027-01-02T17:10:00+07:00")

    def test_newer_scan(self):
        for state in ("failed_attempt", "out_for_delivery"):
            o, changed = self.check(state)
            self.assertEqual((o.state, changed), ("in_transit", [(o, state)]))

    def test_older_or_unclear_scans_change_nothing(self):
        for scan in (("2027-01-02T06:00:00+00:00", "Arrived at hub"), ("", "Arrived at hub"), (self.SCAN[0], "Delivery details updated"), ("", "")):
            o, changed = self.check("out_for_delivery", scan)
            self.assertEqual((o.state, changed), ("out_for_delivery", []), scan)

    def test_another_parcel_is_out(self):
        b, o = book("out_for_delivery", tns=(TN, "TH999999999999A"))
        b.parcel_states.update({TN: "in_transit", "TH999999999999A": "out_for_delivery"})
        self.assertEqual(b.recheck({TN: self.SCAN}, "2027-01-02T17:10:00+07:00"), [])

    def test_the_shop_and_delivered_stay(self):
        self.assertEqual(self.check("delivered")[1], [])
        self.assertEqual(self.check("out_for_delivery", source="app")[1], [])


class SecondLookTest(unittest.TestCase):
    """Weak spots of the first version of this fix."""

    def status(self, text):
        return carriers.status_from_text(text)

    def etr(self, text, status="ON_PROBLEM", *older):
        rows = [{"dateTime": "2027-01-02T10:00:00+07:00", "description": text, "status": "ON_PROBLEM"}, *older]
        return carriers.parse_etrackings("TH1", "flash", {"data": {"status": status, "timelines": [{"details": rows}]}})

    def one_spx(self, milestone, name, text=""):
        rows = [{"tracking_code": "F999", "tracking_name": name, "buyer_description": text, "milestone_code": milestone, "milestone_name": "x", "actual_time": 1798886798, "display_flag": 1}]
        return carriers.parse_spx(TN, {"retcode": 0, "data": {"sls_tracking_info": {"records": rows}}})

    def test_the_reason_may_name_the_delivery(self):
        text = "Pickup attempt was unsuccessful: parcel is not ready for delivery"
        self.assertEqual((self.status(text), self.etr(text).status), ("packed", "packed"))
        self.assertEqual(comp._event_state(text), "packed")

    def test_the_customer_did_not_pick_up(self):
        for text in ("Attempt unsuccessful, recipient did not pick up parcel", "Failed at pickup-point", "Unsuccessful at pickup center"):
            self.assertEqual(self.status(text), "failed_attempt", text)
        self.assertEqual(self.one_spx(6, "Unsuccessful attempt", "Did not pick up").status, "failed_attempt")

    def test_problems_elsewhere_are_no_failed_delivery(self):
        for text in ("Import customs clearance failed", "Problematic parcel at sorting hub", "Parcel failed customs inspection"):
            self.assertEqual(self.status(text), "in_transit", text)
        self.assertEqual(self.one_spx(5, "Import Customs Clearance Failed").status, "in_transit")
        self.assertEqual(self.etr("Import customs clearance failed", "ON_IN_TRANSIT").status, "in_transit")
        self.assertEqual(self.etr("Import customs clearance failed").status, "in_transit")

    def test_thai(self):
        self.assertEqual(self.etr("เข้ารับพัสดุไม่สำเร็จ").status, "packed")
        out = {"dateTime": "2027-01-02T08:00:00+07:00", "description": "x", "status": "ON_SHIPPING"}
        self.assertEqual(self.etr("นำส่งไม่สำเร็จ", "ON_PROBLEM", out).status, "failed_attempt")
        self.assertEqual(self.etr("มีปัญหา").status, "in_transit")

    def test_page_says_to_ship(self):
        for state in ("failed_attempt", "out_for_delivery"):
            self.assertEqual(comp._with_page_status(state, ["To ship", "Estimated delivery date: 27 Dec"]), "packed")
        self.assertEqual(comp._with_page_status("failed_attempt", ["Shipped", "Estimated delivery date: 27 Dec"]), "failed_attempt")

    def test_a_real_failed_attempt_stays_until_the_next_try(self):
        b, o = book()
        b.parcel_states[TN] = "in_transit"
        scans = {TN: ("2027-01-02T18:00:00+07:00", "Arrived at local hub")}
        self.assertEqual(b.recheck(scans, "2027-01-02T18:10:00+07:00", {TN}), [])
        self.assertEqual(o.state, "failed_attempt")
        self.assertEqual(len(b.recheck(scans, "2027-01-02T18:10:00+07:00", set())), 1)

    def test_shop_confirms_what_the_courier_said(self):
        b, o = book("out_for_delivery")
        b.apply(orders.OrderUpdate(shop="shopee", order_numbers=["O"], state="out_for_delivery", source="mail", time=T1406), T1406)
        b.parcel_states[TN] = "in_transit"
        self.assertEqual(b.recheck({TN: ("2027-01-02T18:00:00+07:00", "Arrived at hub")}, "2027-01-02T18:10:00+07:00"), [])

    def test_times(self):
        now = "2027-01-02T18:10:00+07:00"
        for since, scan, moved in (
            ("2027-01-02T08:00:00+00:00", "2027-01-02T10:00:00", 0),  # without a zone: local time, five hours older
            ("2027-01-02T10:00:00+07:00", "2027-01-02T10:00:00+07:00", 0),
            ("2027-01-02T10:00:00+07:00", "2027-01-02T10:00:35+07:00", 0),
            ("2027-01-02T10:00:00+07:00", "2027-01-02T10:01:00+07:00", 1),
        ):
            b, o = book("out_for_delivery", since)
            b.parcel_states[TN] = "in_transit"
            self.assertEqual(len(b.recheck({TN: (scan, "Arrived at hub")}, now)), moved, scan)

    def test_late_news_from_abroad(self):
        b, o = book("out_for_delivery")
        b.parcel_states[TN] = "in_transit"
        self.assertEqual(b.recheck({TN: ("2027-01-02T15:00:00+07:00", "Handed to domestic courier")}, "2027-01-02T18:10:00+07:00"), [])

    def test_same_minute(self):
        app = carriers.imported_track("TH1", "spx", [{"event": "Out for delivery", "time": "2027-01-02T09:00:00+07:00"}])
        hub = carriers.imported_track("TH1", "spx", [{"event": "Arrived at hub", "time": "2027-01-02T09:00:35+07:00"}])
        self.assertEqual(carriers.merge_tracks(app, hub).status, "out_for_delivery")


if __name__ == "__main__":
    unittest.main()
