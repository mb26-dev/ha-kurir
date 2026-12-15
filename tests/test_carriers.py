"""Parser tests that run without Home Assistant (python3 -m unittest discover tests)."""

import importlib.util
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "kurir"
pkg = types.ModuleType("kurir_pkg")
pkg.__path__ = [str(ROOT)]
sys.modules["kurir_pkg"] = pkg
for mod in ("const", "carriers"):
    spec = importlib.util.spec_from_file_location(f"kurir_pkg.{mod}", ROOT / f"{mod}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[f"kurir_pkg.{mod}"] = module
    spec.loader.exec_module(module)
carriers = sys.modules["kurir_pkg.carriers"]

KRABI_HUB = {
    "location_name": "AKRBI-B - เมืองกระบี่",
    "full_address": "TH จังหวัดกระบี่ 81000 อำเภอเมืองกระบี่  665 หมู่ที่ 1 ตำบลอ่าวนาง อำเภอเมืองกระบี่ จังหวัดกระบี่ 81000",
}
SURAT = {
    "location_name": "SORC-A",
    "full_address": "TH จังหวัดสุราษฎร์ธานี 84000 อำเภอเมืองสุราษฎร์ธานี",
}
EMPTY = {"location_name": "", "full_address": ""}

SPX_OUT_FOR_DELIVERY = {
    "retcode": 0,
    "data": {
        "sls_tracking_info": {
            "records": [
                {"tracking_code": "F600", "tracking_name": "Out For Delivery", "buyer_description": "Parcel is out for delivery", "display_flag": 1, "actual_time": 1795403725, "current_location": EMPTY, "next_location": EMPTY, "milestone_code": 6, "milestone_name": "Out for delivery"},
                {"tracking_code": "F599", "tracking_name": "Enter Last Mile Hub", "buyer_description": "Parcel has arrived at station", "display_flag": 1, "actual_time": 1795395267, "current_location": KRABI_HUB, "next_location": EMPTY, "milestone_code": 5, "milestone_name": "In transit"},
                {"tracking_code": "F580", "tracking_name": "Domestic Line Haul End", "buyer_description": "System reminder", "display_flag": 0, "actual_time": 1795389857, "current_location": EMPTY, "next_location": EMPTY, "milestone_code": 5, "milestone_name": "In transit"},
                {"tracking_code": "F540", "tracking_name": "Left Domestic Sorting Center", "buyer_description": "Parcel has departed from station ", "display_flag": 1, "actual_time": 1795360782, "current_location": EMPTY, "next_location": KRABI_HUB, "milestone_code": 5, "milestone_name": "In transit"},
                {"tracking_code": "F510", "tracking_name": "Enter Domestic Sorting Center", "buyer_description": "Parcel has arrived at station :SORC-A", "display_flag": 1, "actual_time": 1795330250, "current_location": SURAT, "next_location": KRABI_HUB, "milestone_code": 5, "milestone_name": "In transit"},
                {"tracking_code": "F399", "tracking_name": "Import Customs Cleared", "buyer_description": "Parcel has cleared import customs", "display_flag": 1, "actual_time": 1795183200, "current_location": {"location_name": "BANGKOK", "full_address": "TH  BANGKOK"}, "next_location": EMPTY, "milestone_code": 4, "milestone_name": "Arrived"},
                {"tracking_code": "F341", "tracking_name": "Departure From Origin Port", "buyer_description": "departed", "display_flag": 1, "actual_time": 1795079400, "current_location": {"location_name": "SHENZHEN", "full_address": "CN  Shenzhen"}, "next_location": EMPTY, "milestone_code": 3, "milestone_name": "In transit to"},
            ]
        }
    },
}

SPX_PACKED = {
    "retcode": 0,
    "data": {"sls_tracking_info": {"records": [
        {"tracking_code": "F000", "tracking_name": "Manifested", "buyer_description": "We have received your order", "display_flag": 1, "actual_time": 1795150920, "current_location": EMPTY, "next_location": EMPTY, "milestone_code": 1, "milestone_name": "Preparing to ship"},
        {"tracking_code": "A000", "tracking_name": "SLSTN Created", "buyer_description": "x", "display_flag": 0, "actual_time": 1795150919, "milestone_code": 1},
    ]}},
}

SPX_DELIVERED = {
    "retcode": 0,
    "data": {"sls_tracking_info": {"records": [
        {"tracking_code": "F980", "tracking_name": "Delivered", "buyer_description": "Parcel has been delivered", "display_flag": 1, "actual_time": 1795420000, "current_location": EMPTY, "next_location": EMPTY, "milestone_code": 8, "milestone_name": "Delivered"},
    ]}},
}

SPX_NOT_FOUND = {"retcode": 2, "message": "ref record not unique"}

FLASH = {
    "code": 1,
    "data": {"list": [
        {"pno_display": "TH65019C6BG26H0", "state": 2, "routes": [
            {"route_action": "DELIVERY_MARKER", "routed_at": "2026-11-22 18:38:48", "message": "พัสดุของคุณนำส่งไม่สำเร็จ【อ่าวนาง】"},
            {"route_action": "DELIVERY_TICKET_CREATION_SCAN", "routed_at": "2026-11-22 12:06:00", "message": "กำลังนำส่ง【กระบี่】"},
            {"route_action": "SHIPMENT_WAREHOUSE_SCAN", "routed_at": "2026-11-20 04:57:00", "message": "ออกจาก【พังงา】"},
        ]},
        {"pno_display": "TH65019CKJXM3H0", "state": 5, "routes": [
            {"route_action": "DELIVERY_CONFIRM", "routed_at": "2026-11-21 19:41:09", "message": "นำส่งสำเร็จ【กระบี่】"},
        ]},
        {"pno_display": "TH65019D41ZJ2H0", "state": 1, "routes": []},
    ]},
}

ETR = {
    "meta": {"code": 200},
    "data": {"trackingNo": "TH01234567890A", "status": "ON_DELIVERED", "timelines": [
        {"date": "2026-11-22", "details": [
            {"dateTime": "2026-11-22T18:38:00+07:00", "status": "ON_DELIVERED", "description": "Delivery failed - Problematic parcel, Ao Nang, Krabi - Shipping by Flash"},
            {"dateTime": "2026-11-22T12:06:00+07:00", "status": "ON_SHIPPING", "description": "Out for delivery, Krabi - Shipping by Flash"},
            {"dateTime": "2026-11-20T08:33:00+07:00", "status": "ON_OTHER_STATUS", "description": "08:33, Krabi - Shipping by Flash"},
            {"dateTime": "2026-11-19T21:01:00+07:00", "status": "ON_OTHER_STATUS", "description": "Parcel in transit from Surat Thani, Surat Thani - Shipping by Flash"},
            {"dateTime": "2026-11-18T21:54:00+07:00", "status": "ON_PICKED_UP", "description": "Picked up, Delivery staff phone number 0958721459 - Shipping by Flash"},
        ]}
    ]},
}


class TestDetect(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(carriers.detect_carrier("SPXTH06735947878B"), "spx")
        self.assertEqual(carriers.detect_carrier("spxmy0123456789ab"), "spx")
        self.assertEqual(carriers.detect_carrier("TH65019C6BG26H0"), "flash")
        self.assertEqual(carriers.detect_carrier("EF123456789TH"), "thaipost")
        self.assertIsNone(carriers.detect_carrier("123"))

    def test_find_in_text(self):
        text = "Parcel TH65019CZ7KV8H0 delayed. Shopee: SPXTH06250800314B, again TH65019CZ7KV8H0"
        self.assertEqual(
            carriers.find_tracking_numbers(text),
            [("TH65019CZ7KV8H0", "flash"), ("SPXTH06250800314B", "spx")],
        )

    def test_spx_country(self):
        self.assertEqual(carriers.spx_country("SPXVN0123456789", "th"), "vn")
        self.assertEqual(carriers.spx_country("SPXXX0123456789", "my"), "my")


class TestSpx(unittest.TestCase):
    def test_out_for_delivery(self):
        r = carriers.parse_spx("SPXTH06735947878B", SPX_OUT_FOR_DELIVERY)
        self.assertEqual(r.status, "out_for_delivery")
        self.assertEqual(r.step, 3)
        self.assertEqual(r.event, "Out for delivery")
        self.assertEqual(len(r.events), 6)  # hidden record dropped
        self.assertEqual(r.events[1].location, "Krabi")
        self.assertEqual(r.events[2].location, "→ Krabi")
        self.assertEqual(r.events[3].location, "Surat Thani")
        self.assertEqual(r.events[4].location, "Bangkok")
        self.assertEqual(r.events[5].location, "Shenzhen")
        self.assertTrue(r.time.endswith("+00:00"))

    def test_packed(self):
        r = carriers.parse_spx("SPXTH06250800314B", SPX_PACKED)
        self.assertEqual(r.status, "packed")
        self.assertEqual(r.step, 2)

    def test_delivered(self):
        r = carriers.parse_spx("SPXTH1", SPX_DELIVERED)
        self.assertEqual(r.status, "delivered")
        self.assertEqual(r.delivered_at, r.time)

    def test_not_found(self):
        self.assertIsNone(carriers.parse_spx("SPXTH1", SPX_NOT_FOUND))


class TestFlash(unittest.TestCase):
    def test_parse(self):
        res = carriers.parse_flash(FLASH)
        self.assertEqual(res["TH65019C6BG26H0"].status, "failed_attempt")
        self.assertEqual(res["TH65019C6BG26H0"].events[1].location, "Krabi")
        self.assertEqual(res["TH65019C6BG26H0"].events[2].location, "Phang Nga")
        self.assertEqual(res["TH65019C6BG26H0"].time, "2026-11-22T18:38:48+07:00")
        self.assertEqual(res["TH65019CKJXM3H0"].status, "delivered")
        self.assertEqual(res["TH65019D41ZJ2H0"].status, "packed")


class TestEtrackings(unittest.TestCase):
    def test_failed_attempt(self):
        r = carriers.parse_etrackings("TH01234567890A", "flash", ETR)
        self.assertEqual(r.status, "failed_attempt")
        self.assertEqual(r.events[0].event, "Delivery attempt failed")
        self.assertEqual(r.events[1].event, "Out for delivery")
        self.assertEqual(r.events[1].location, "Krabi")
        self.assertEqual(r.events[2].event, "In transit")
        self.assertEqual(r.events[3].event, "Departed hub")
        self.assertEqual(r.events[4].event, "Picked up by courier")
        self.assertEqual(r.events[4].location, "")

    def test_scrub_stored(self):
        stored = {"tracking_number": "TH1", "event": "18:03", "location": "Delivery staff phone number 0645980037",
                  "events": [{"time": "", "event": "09:20", "location": "Delivery staff phone number 0958721459"}]}
        r = carriers.TrackResult.from_dict(stored)
        self.assertEqual(r.event, "In transit")
        self.assertEqual(r.location, "")
        self.assertEqual(r.events[0].event, "In transit")
        self.assertEqual(r.events[0].location, "")


class TestChinesePlaces(unittest.TestCase):
    def test_province_and_city(self):
        self.assertEqual(carriers.scrub_location("浙江,嘉兴市"), "Zhejiang, Jiaxing")
        self.assertEqual(carriers.scrub_location("浙江,嘉兴市,秀洲区,高照"), "Zhejiang, Jiaxing")
        self.assertEqual(carriers.scrub_location("广东省深圳市宝安区"), "Guangdong, Shenzhen")

    def test_municipality_not_doubled(self):
        self.assertEqual(carriers.scrub_location("上海市,上海市"), "Shanghai")

    def test_unknown_place(self):
        self.assertEqual(carriers.scrub_location("某某转运中心"), "China")

    def test_mixed_text_keeps_latin(self):
        self.assertEqual(carriers.scrub_location("DGHub 转运"), "DGHub")

    def test_next_location_arrow(self):
        self.assertEqual(carriers.scrub_location("→ 浙江,嘉兴市"), "→ Zhejiang, Jiaxing")

    def test_latin_and_thai_unchanged(self):
        self.assertEqual(carriers.scrub_location("Bangkok"), "Bangkok")
        self.assertEqual(carriers.scrub_location(""), "")

    def test_spx_cross_border(self):
        payload = {
            "retcode": 0,
            "data": {"sls_tracking_info": {"records": [
                {"tracking_code": "F100", "tracking_name": "Dropoff Done By Cross Border Seller", "buyer_description": "", "display_flag": 1,
                 "actual_time": 1795443070, "current_location": {"location_name": "浙江,嘉兴市", "full_address": ""},
                 "next_location": EMPTY, "milestone_code": 2, "milestone_name": "Packed"},
            ]}},
        }
        r = carriers.parse_spx("SPXTH06724370609B", payload)
        self.assertIsNotNone(r)
        self.assertEqual(r.location, "Zhejiang, Jiaxing")
        self.assertEqual(r.events[0].location, "Zhejiang, Jiaxing")

    def test_stored_state_cleaned(self):
        stored = {"tracking_number": "SPXTH1", "location": "浙江,嘉兴市",
                  "events": [{"time": "", "event": "Dropoff", "location": "浙江,嘉兴市,秀洲区,高照"}]}
        r = carriers.TrackResult.from_dict(stored)
        self.assertEqual(r.location, "Zhejiang, Jiaxing")
        self.assertEqual(r.events[0].location, "Zhejiang, Jiaxing")


class TestSpxDropoff(unittest.TestCase):
    def _one(self, code, name):
        return {"retcode": 0, "data": {"sls_tracking_info": {"records": [
            {"tracking_code": code, "tracking_name": name, "buyer_description": "", "display_flag": 1,
             "actual_time": 1795443070, "current_location": EMPTY, "next_location": EMPTY,
             "milestone_code": 5, "milestone_name": "In transit"}]}}}

    def test_domestic_dropoff(self):
        r = carriers.parse_spx("SPXTH1", self._one("F098", "Dropoff Done By Domestic Seller"))
        self.assertEqual(r.event, "Handed to courier by seller")

    def test_unknown_dropoff_code(self):
        r = carriers.parse_spx("SPXTH1", self._one("F097", "Dropoff Done By Someone"))
        self.assertEqual(r.event, "Handed to courier by seller")

    def test_unknown_pickup_code(self):
        r = carriers.parse_spx("SPXTH1", self._one("F099", "Pickup From Domestic Seller"))
        self.assertEqual(r.event, "Picked up by courier")

    def test_unknown_other_code_keeps_text(self):
        r = carriers.parse_spx("SPXTH1", self._one("F777", "Something New"))
        self.assertEqual(r.event, "Something New")


class TestRoundTrip(unittest.TestCase):
    def test_dict(self):
        r = carriers.parse_spx("SPXTH06735947878B", SPX_OUT_FOR_DELIVERY)
        again = carriers.TrackResult.from_dict(r.as_dict())
        self.assertEqual(again.as_dict(), r.as_dict())




CAINIAO_IN_TRANSIT = {
    "success": True,
    "module": [{
        "mailNo": "AP00100290840062", "originCountry": "Mainland China", "destCountry": "Thailand", "status": "DELIVERING",
        "detailList": [
            {"time": 1795990529000, "actionCode": "CW_INBOUND", "standerdDesc": "Received by warehouse", "desc": "Received by warehouse"},
            {"time": 1795988700000, "actionCode": "CW_SIGN_IN_SUCCESS", "standerdDesc": "Arrived at warehouse", "desc": "Arrived at warehouse"},
            {"time": 1795975858000, "actionCode": "SC_OUTBOUND_SUCCESS", "standerdDesc": "Outbound in sorting center", "desc": "[Fenggang Town] Departed from sorting center"},
            {"time": 1795973723000, "actionCode": "SC_INBOUND_SUCCESS", "standerdDesc": "Inbound in sorting center", "desc": "[Fenggang Town] Processing at sorting center"},
            {"time": 1795945927000, "actionCode": "PU_PICKUP_SUCCESS", "standerdDesc": "Accepted by carrier", "desc": "Received by logistics company"},
        ],
    }],
}

CAINIAO_DELIVERED = {
    "success": True,
    "module": [{
        "mailNo": "LP00654321987654", "status": "DELIVERED",
        "detailList": [
            {"time": 1787129880000, "actionCode": "GTMS_SIGNED", "standerdDesc": "Package delivered", "desc": "The shipment has been successfully delivered"},
            {"time": 1787118024000, "actionCode": "GTMS_DO_DEPART", "standerdDesc": "Out for delivery", "desc": "[Krabi] Out for delivery"},
            {"time": 1786960000000, "actionCode": "CC_IM_SUCCESS", "standerdDesc": "Import customs clearance complete", "desc": "Import customs clearance complete"},
            {"time": 1786950000000, "actionCode": "XX_NEW_CODE", "standerdDesc": "Something new", "desc": "[深圳] Something new"},
        ],
    }],
}


class CainiaoTests(unittest.TestCase):
    def test_detect(self):
        self.assertEqual(carriers.detect_carrier("AP00100290840062"), "cainiao")
        self.assertEqual(carriers.detect_carrier("lp00654321987654"), "cainiao")
        self.assertIsNone(carriers.detect_carrier("AP123"))
        found = carriers.find_tracking_numbers("Your package AP00100290840062 has an update")
        self.assertEqual(found, [("AP00100290840062", "cainiao")])

    def test_in_transit(self):
        res = carriers.parse_cainiao(CAINIAO_IN_TRANSIT)["AP00100290840062"]
        self.assertEqual(res.status, "in_transit")
        self.assertEqual(res.event, "Arrived at origin warehouse")
        self.assertEqual(res.carrier, "cainiao")
        self.assertEqual(res.events[2].event, "Departed hub")
        self.assertEqual(res.events[2].location, "Fenggang Town")
        self.assertEqual(res.events[-1].event, "Picked up by courier")
        self.assertTrue(res.time.startswith("2026-11-29T22:15:29"))

    def test_delivered_and_unknown_code(self):
        res = carriers.parse_cainiao(CAINIAO_DELIVERED)["LP00654321987654"]
        self.assertEqual(res.status, "delivered")
        self.assertEqual(res.delivered_at, res.time)
        self.assertEqual(res.events[1].event, "Out for delivery")
        self.assertEqual(res.events[1].location, "Krabi")
        self.assertEqual(res.events[2].event, "Cleared import customs")
        self.assertEqual(res.events[3].event, "In transit")
        self.assertEqual(res.events[3].location, "Shenzhen")

    def test_bad_payload(self):
        self.assertEqual(carriers.parse_cainiao({"success": False}), {})
        self.assertEqual(carriers.parse_cainiao({"success": True, "module": [{"mailNo": "AP00100290840062", "status": "WAIT", "detailList": []}]})["AP00100290840062"].status, "packed")


COMPANION = (
    {"time": "2026-12-09T09:40:00", "event": "Out for delivery", "location": "Krabi"},
    {"time": "2026-12-08 21:10", "event": "Arrived at hub", "location": "Krabi"},
)


class ImportMergeTest(unittest.TestCase):

    def test_imported_status_and_time(self):
        res = carriers.imported_track("TH65019EM0NQ3H0", "flash", list(COMPANION))
        self.assertEqual(res.status, "out_for_delivery")
        self.assertEqual(res.event, "Out for delivery")
        self.assertTrue(res.time.endswith("+07:00"))
        self.assertEqual(res.source, "Kurir Companion")
        thai = carriers.imported_track("X2", "flash", [{"time": "2026-12-09T11:00", "event": "Out for delivery", "location": "เมืองกระบี่"}])
        self.assertEqual(thai.location, "Krabi")

    def test_status_from_text(self):
        self.assertEqual(carriers.status_from_text("Package delivered to receiver"), "delivered")
        self.assertEqual(carriers.status_from_text("Delivery unsuccessful"), "failed_attempt")
        self.assertEqual(carriers.status_from_text("Will attempt to deliver today"), "out_for_delivery")
        self.assertEqual(carriers.status_from_text("Departed sorting center"), "in_transit")

    def test_merge_newer_source_wins_and_dedupes(self):
        courier = carriers.TrackResult(
            tracking_number="TH65019EM0NQ3H0",
            carrier="flash",
            status="in_transit",
            source="eTrackings",
            events=[
                carriers.TrackEvent(time="2026-12-08T21:10:00+07:00", event="Arrived at DC"),
                carriers.TrackEvent(time="2026-12-08T08:00:00+07:00", event="Picked up"),
            ],
        )
        courier.event, courier.time = "Arrived at DC", "2026-12-08T21:10:00+07:00"
        imported = carriers.imported_track("TH65019EM0NQ3H0", "flash", list(COMPANION))
        merged = carriers.merge_tracks(courier, imported)
        self.assertEqual(merged.status, "out_for_delivery")
        self.assertEqual(len(merged.events), 3)
        self.assertEqual(merged.source, "eTrackings + Kurir Companion")
        # An older courier answer afterwards does not roll the status back.
        again = carriers.merge_tracks(merged, courier)
        self.assertEqual(again.status, "out_for_delivery")
        self.assertEqual(len(again.events), 3)

    def test_delivered_wins_and_empty_source_ignored(self):
        delivered = carriers.imported_track("X1", "spx", [{"time": "2026-12-09T12:00:00", "event": "Delivered"}])
        empty = carriers.TrackResult(tracking_number="X1", carrier="spx", status="pending")
        self.assertIs(carriers.merge_tracks(delivered, empty), delivered)
        late = carriers.imported_track("X1", "spx", [{"time": "2026-12-09T13:00:00", "event": "In transit"}])
        self.assertEqual(carriers.merge_tracks(delivered, late).status, "delivered")


class ShopAndPlaceTest(unittest.TestCase):
    def test_default_shop(self):
        self.assertEqual(carriers.default_shop("cainiao"), "aliexpress")
        self.assertEqual(carriers.default_shop("spx"), "shopee")
        self.assertEqual(carriers.default_shop("flash"), "")
        self.assertEqual(carriers.default_shop(""), "")

    def test_stored_thai_location_is_translated(self):
        stored = {"status": "out_for_delivery", "events": [{"time": "2026-12-09T11:00:00+07:00", "event": "Out for delivery", "location": "เมืองกระบี่"}], "location": "เมืองกระบี่"}
        res = carriers.TrackResult.from_dict({"tracking_number": "X3", "carrier": "flash", **stored})
        self.assertEqual(res.location, "Krabi")
        self.assertEqual(res.events[0].location, "Krabi")
        self.assertEqual(carriers.scrub_location("ร้านไม่รู้จัก"), "")


if __name__ == "__main__":
    unittest.main()
