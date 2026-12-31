"""Weak spots found in the review of 1.0.0b19."""

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from _loader import load

mods = load("const", "carriers", "orders", "mailtext", "mailparse", "companion", "polling", "imap_source")
carriers, orders, mailtext, mailparse, comp, polling, imap = (
    mods[n] for n in ("carriers", "orders", "mailtext", "mailparse", "companion", "polling", "imap_source")
)
NOW = "2026-12-31T20:00:00+07:00"
TZ = timezone(timedelta(hours=7))


def raw(subject="hi", sender="x@example.com", charset="utf-8", mid="<a@b>", body="hello", kind="plain"):
    return (
        f"From: {sender}\r\nSubject: {subject}\r\nDate: Thu, 31 Dec 2026 10:00:00 +0700\r\n"
        f"Message-ID: {mid}\r\nContent-Type: text/{kind}; charset={charset}\r\n\r\n{body}"
    ).encode("latin-1")


def upd(shop="lazada", numbers=("O1",), state="", source="mail", tns=(), time=NOW):
    return orders.OrderUpdate(shop=shop, order_numbers=list(numbers), state=state, source=source, time=time, tracking_numbers=list(tns))


class AliExpressLinkTest(unittest.TestCase):
    """The mail about a package names its orders only in the links."""

    LINK = "https://www.aliexpress.com/ssr/300002636/x?disableNav=YES&amp;o_ids={}&amp;tracelog=1"

    def mail(self, *order_ids, host_ok=True, subject="Package 865026907500 has an update"):
        links = "".join(f'<a href="{self.LINK.format(o)}">Track</a>' for o in order_ids)
        if not host_ok:
            links = links.replace("www.aliexpress.com", "www.example.com")
        return mailparse.parse_mail(mailtext.parse_raw(raw(subject, "transaction@notice.aliexpress.com", body=links, kind="html")))

    def test_package_mail_is_linked_to_its_order(self):
        u = self.mail("3078330114526831", "3078330114526831")
        self.assertEqual((u.order_numbers, u.tracking_numbers), (["3078330114526831"], ["865026907500"]))

    def test_one_package_with_two_orders(self):
        self.assertEqual(self.mail("3078551495806831", "3078281075646831").order_numbers, ["3078551495806831", "3078281075646831"])
        self.assertEqual(self.mail("3078551495806831,3078281075646831").order_numbers, ["3078551495806831", "3078281075646831"])

    def test_other_hosts_and_other_values_do_not_count(self):
        self.assertEqual(self.mail("3078330114526831", host_ok=False).order_numbers, [])
        self.assertEqual(self.mail("12345").order_numbers, [])

    def test_order_mail_keeps_the_number_of_its_subject(self):
        u = self.mail("3078330114526831", subject="Order 3078551495806831: order shipped")
        self.assertEqual((u.order_numbers, u.tracking_numbers), (["3078551495806831"], []))

    def test_carrier_of_an_aliexpress_package(self):
        self.assertEqual(carriers.carrier_for("865026907500", "aliexpress"), "cainiao")
        self.assertEqual(carriers.carrier_for("AETH0000133172DDP", "aliexpress"), "cainiao")

    def test_cainiao_names_the_local_number(self):
        res = carriers.parse_cainiao({"success": True, "module": [{"mailNo": "AP00100291304864", "copyRealMailNo": "864981934445", "status": "DELIVERING", "detailList": []}]})
        track = res["AP00100291304864"]
        self.assertEqual(track.alias, "864981934445")
        again = carriers.TrackResult.from_dict(track.as_dict())
        self.assertEqual(again.alias, "864981934445")
        self.assertEqual(carriers.resolve_alias({"AP00100291304864": {"track": track.as_dict()}}, "864981934445"), "AP00100291304864")
        self.assertEqual(carriers.resolve_alias({}, "864981934445"), "864981934445")


class CarrierForTest(unittest.TestCase):
    def test_numbers_of_other_couriers_become_parcels(self):
        for tn in ("LEXPU0123456789", "NJVTH12345678"):
            self.assertEqual(carriers.carrier_for(tn, "lazada"), "other")
        self.assertEqual(carriers.carrier_for("TH65019H3BB06H0", "lazada"), "flash")

    def test_package_references_and_words_do_not(self):
        self.assertIsNone(carriers.carrier_for("LXBTH000276723791", "lazada"))
        self.assertIsNone(carriers.carrier_for("BESTCONTROLLER", "shopee"))


class MultiParcelTest(unittest.TestCase):
    def two(self, a="delivered", b="in_transit"):
        book = orders.OrderBook()
        book.apply(upd(state="shipped", tns=["TH111111111111", "TH222222222222"]), NOW)
        book.apply_parcel_state("TH111111111111", a, NOW)
        book.apply_parcel_state("TH222222222222", b, NOW)
        return book

    def test_delivery_of_one_parcel_does_not_close_the_order(self):
        book = self.two(a="out_for_delivery")
        book.apply(upd(state="delivered", tns=["TH111111111111"]), NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "in_transit")
        self.assertEqual(list(book.delivered_parcels()), ["TH111111111111"])
        book.apply(upd(state="delivered", tns=["TH222222222222"]), NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "delivered")

    def test_the_shop_closes_the_whole_order_when_it_names_no_parcel(self):
        book = self.two()
        book.apply(upd(state="delivered"), NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "delivered")

    def test_lazada_package_reference_never_holds_an_order_back(self):
        book = orders.OrderBook()
        book.apply(upd(state="in_transit", source="companion", tns=["LXBTH000276723791", "TH65019GX2703H0"]), NOW)
        book.apply_parcel_state("TH65019GX2703H0", "out_for_delivery", NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "out_for_delivery")
        book.apply(upd(state="delivered", source="companion", tns=["TH65019GX2703H0"]), NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "delivered")

    def test_a_mail_that_names_only_the_reference_closes_the_order(self):
        book = orders.OrderBook()
        book.apply(upd(state="in_transit", tns=["LXBTH000276723791", "TH65019GX2703H0"]), NOW)
        book.apply_parcel_state("TH65019GX2703H0", "in_transit", NOW)
        book.apply(upd(state="delivered", tns=["LXBTH000276723791"]), NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "delivered")

    def test_aliexpress_waits_for_a_package_without_scans(self):
        book = orders.OrderBook()
        book.apply(upd("aliexpress", state="in_transit", tns=["AP00100000000001"]), NOW)
        book.apply(upd("aliexpress", state="in_transit", tns=["AP00100000000002"]), NOW)
        book.apply(upd("aliexpress", state="delivered", tns=["AP00100000000001"]), NOW)
        self.assertNotEqual(book.orders["aliexpress:O1"].state, "delivered")

    def test_two_numbers_of_one_parcel_become_one(self):
        book = orders.OrderBook()
        book.apply(upd("aliexpress", state="in_transit", tns=["AP00100000000001"]), NOW)
        book.apply_parcel_state("AP00100000000001", "in_transit", NOW)
        book.apply(upd("aliexpress", state="delivered", tns=["864981934445"]), NOW)
        self.assertEqual(book.orders["aliexpress:O1"].state, "in_transit")
        changed = book.merge_parcel("864981934445", "AP00100000000001", NOW)
        self.assertEqual((book.orders["aliexpress:O1"].state, book.orders["aliexpress:O1"].parcels), ("delivered", ["AP00100000000001"]))
        self.assertEqual(len(changed), 1)

    def test_a_returned_parcel_is_not_overwritten(self):
        book = self.two(b="returned")
        self.assertNotIn("TH222222222222", book.delivered_parcels())


class MailSafetyTest(unittest.TestCase):
    def test_unknown_charset_and_raw_headers(self):
        self.assertEqual(mailtext.parse_raw(raw(charset="unknown-8bit")).text, "hello")
        self.assertTrue(mailtext.parse_raw(raw(mid="<\xe9@b>")).message_id)
        self.assertEqual(mailtext.parse_raw(raw().replace(b"Thu, 31 Dec 2026", b"Thu, \xe9\xe9")).received, "")

    def test_a_broken_mail_does_not_stop_the_others(self):
        class Client:
            capabilities = ("IMAP4REV1",)
            def login(self, *a): pass
            def logout(self): pass
            def select(self, *a, **k): return "OK", [b""]
            def response(self, code): return code, [b"7"]
            def uid(self, cmd, *a):
                if cmd == "SEARCH":
                    return "OK", [b"1 2"]
                return "OK", [(b"x", raw(mid=f"<{a[0]}@b>"))]
        real, calls = imap.parse_raw, []
        def broken(data):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("boom")
            return real(data)
        imap.parse_raw = broken
        try:
            box = imap.MailboxConfig("a", "h", 993, "u", "p", ["INBOX"])
            rows = imap.MailboxFetcher(box, lambda h, p: Client()).fetch_pending()
        finally:
            imap.parse_raw = real
        self.assertEqual([r[2].text for r in rows], ["", "hello"])

    def test_nothing_is_marked_after_the_folder_was_rebuilt(self):
        stored = []
        class Client:
            capabilities = ("IMAP4REV1",)
            validity = b"7"
            def login(self, *a): pass
            def logout(self): pass
            def select(self, *a, **k): return "OK", [b""]
            def response(self, code): return code, [Client.validity]
            def uid(self, cmd, *a):
                if cmd == "SEARCH":
                    return "OK", [b"1"]
                if cmd == "STORE":
                    stored.append(a[0])
                    return "OK", []
                return "OK", [(b"x", raw())]
        box = imap.MailboxConfig("a", "h", 993, "u", "p", ["INBOX"])
        fetcher = imap.MailboxFetcher(box, lambda h, p: Client())
        handles = [r[0] for r in fetcher.fetch_pending()]
        Client.validity = b"8"
        fetcher.mark_done(handles)
        self.assertEqual(stored, [])
        Client.validity = b"7"
        fetcher.mark_done(handles)
        self.assertEqual(stored, ["1"])

    def test_only_real_shop_domains(self):
        for bad in ("promo@shopee.attacker.th", "x@lazada.evil.com", "shopee.co.th", "x@notshopee.co.th", "x@shopee.co.th.evil.com"):
            self.assertIsNone(mailparse.detect_shop(bad), bad)
        for good, want in (("info@mail.shopee.co.th", ("shopee", "th")), ("noreply@lazada.com.my", ("lazada", "my")),
                           ("a@lazada.sg", ("lazada", "sg")), ("a@notice.aliexpress.com", ("aliexpress", "")), ("a@shopee.vn", ("shopee", "vn"))):
            self.assertEqual(mailparse.detect_shop(good), want)

    def test_all_sample_senders_still_count(self):
        for path in (Path(__file__).parent / "fixtures" / "mails").glob("*.json"):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["expect"]["order_numbers"]:
                self.assertIsNotNone(mailparse.detect_shop(data["sender"]), data["sender"])


class NumberTest(unittest.TestCase):
    def test_push_with_a_hash(self):
        u = comp.push_to_update("shopee", "Order #261231ABCDEFGH has been delivered", "", {"261231ABCDEFGH": "order"}, NOW)
        self.assertEqual((u.order_numbers, u.state), (["261231ABCDEFGH"], "delivered"))

    def test_app_order_numbers_never_carry_a_hash(self):
        self.assertEqual(comp._order_number({"order_number": "#261231abcdefgh"}), "261231ABCDEFGH")
        self.assertEqual(comp._order_number({"detail_text": "Order No: #261231001234567"}), "261231001234567")


class CancelledInTheAppTest(unittest.TestCase):
    def test_the_app_writes_the_state_with_a_capital(self):
        book = orders.OrderBook()
        book.apply(upd(state="packed"), NOW)
        for u in comp.companion_to_updates({"shop": "lazada", "ok": True, "closed_items": [{"order_number": "O1", "state": "Cancelled"}]}, NOW)[0]:
            book.apply(u, NOW)
        self.assertEqual(book.orders["lazada:O1"].state, "cancelled")


class YearTest(unittest.TestCase):
    def when(self, day, mon, now):
        return comp._when(day, mon, None, "10", "00", now)[:10]

    def test_year_of_a_date_without_one(self):
        self.assertEqual(self.when("1", "Jan", datetime(2026, 12, 31, 20, tzinfo=TZ)), "2027-01-01")
        self.assertEqual(self.when("31", "Dec", datetime(2027, 1, 1, 9, tzinfo=TZ)), "2026-12-31")
        self.assertEqual(self.when("5", "Dec", datetime(2026, 11, 20, tzinfo=TZ)), "2025-12-05")
        self.assertEqual(self.when("29", "Feb", datetime(2027, 1, 5, tzinfo=TZ)), "2024-02-29")

    def test_last_activity_compares_instants(self):
        book = orders.OrderBook()
        book.apply(upd(state="shipped", time="2027-01-01T00:15:00+07:00"), "2027-01-01T00:15:00+07:00")
        book.apply(upd(state="in_transit", time="2026-12-31T23:30:00+00:00"), "2027-01-01T06:31:00+07:00")
        self.assertEqual(book.orders["lazada:O1"].last_activity, "2026-12-31T23:30:00+00:00")


class QuotaAndStorageTest(unittest.TestCase):
    def test_closed_parcels_need_no_paid_request(self):
        book = orders.OrderBook()
        book.apply(upd(state="cancelled", tns=["TH111111111111"]), NOW)
        book.apply(upd(numbers=["O2"], state="shipped", tns=["TH222222222222"]), NOW)
        parcels = {tn: {"track": {"status": "in_transit"}} for tn in ("TH111111111111", "TH222222222222", "TH333333333333")}
        parcels["TH444444444444"] = {"track": {"status": "returned"}}
        self.assertEqual(polling.closed_parcels(parcels, book.orders.values()), {"TH111111111111", "TH444444444444"})

    def test_no_connection_is_told_apart(self):
        class ClientConnectorError(OSError):
            pass
        self.assertTrue(carriers.never_sent(ClientConnectorError()))
        self.assertFalse(carriers.never_sent(TimeoutError()))
        self.assertFalse(carriers.never_sent(OSError()))

    def test_old_closed_orders_are_forgotten(self):
        book = orders.OrderBook()
        book.apply(upd(numbers=["OLD"], state="delivered", tns=["TH111111111111"], time="2026-05-01T10:00:00+07:00"), "2026-05-01T10:00:00+07:00")
        book.apply_parcel_state("TH111111111111", "delivered", NOW)
        book.apply(upd(numbers=["NEW"], state="delivered"), NOW)
        book.apply(upd(numbers=["OPEN"], state="shipped", time="2026-05-01T10:00:00+07:00"), NOW)
        self.assertEqual(book.prune(NOW, 180, set()), 1)
        self.assertEqual(sorted(book.orders), ["lazada:NEW", "lazada:OPEN"])
        self.assertEqual(book.parcel_states, {})


class PendingSyncTest(unittest.TestCase):
    """A command that gets no answer is sent again."""

    def setUp(self):
        self.p = comp.PendingSyncs()

    def test_answer_ends_the_wait(self):
        self.p.sent("shopee", True)
        self.p.answered("shopee")
        self.assertIsNone(self.p.retry("shopee", 18, False))

    def test_no_answer_is_asked_again_with_the_same_search(self):
        self.p.sent("shopee", True)
        self.assertEqual(self.p.retry("shopee", 18, False), True)
        self.p.sent("shopee", False)
        self.assertEqual(self.p.retry("shopee", 18, False), True)

    def test_a_busy_app_has_the_command(self):
        self.p.sent("shopee", False)
        self.assertIsNone(self.p.retry("shopee", 14, True))
        self.assertIsNone(self.p.retry("shopee", 14, False))

    def test_never_in_the_evening_but_the_search_is_made_up_in_the_morning(self):
        self.p.sent("shopee", True)
        self.assertIsNone(self.p.retry("shopee", 19, False))
        self.assertTrue(self.p.wants_discovery("shopee"))
        self.p.sent("shopee", False)
        self.assertEqual(self.p.retry("shopee", 7, False), True)
        self.p.answered("shopee")
        self.assertFalse(self.p.wants_discovery("shopee"))

    def test_silence_is_reported_once(self):
        self.assertEqual([self.p.hour_without_answer("shopee", 10) for _ in range(5)], [False] * 5)
        out = []
        for _ in range(5):
            self.p.sent("shopee", False)
            out.append(self.p.hour_without_answer("shopee", 10))
        self.assertEqual(out, [False, False, True, False, False])

    def test_a_silent_evening_is_no_alarm_in_the_morning(self):
        self.p.sent("shopee", False)
        self.p.hour_without_answer("shopee", 17)
        self.p.hour_without_answer("shopee", 18)
        self.assertFalse(self.p.hour_without_answer("shopee", 7))
        self.assertFalse(self.p.hour_without_answer("shopee", 8))


if __name__ == "__main__":
    unittest.main()
