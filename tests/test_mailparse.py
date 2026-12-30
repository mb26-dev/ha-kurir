"""Shop mail parsers: real Thailand fixtures plus generic cases for other countries."""

import json
import unittest
from pathlib import Path

from _loader import load

mods = load("const", "carriers", "orders", "mailtext", "mailparse")
mailparse, mailtext = mods["mailparse"], mods["mailtext"]
FIXTURES = Path(__file__).parent / "fixtures" / "mails"


def msg(sender, subject, text, received="2026-12-20T10:00:00+07:00"):
    return mailtext.MailMessage(message_id="", sender=sender, subject=subject, received=received, text=text)


class FixtureTest(unittest.TestCase):
    def test_fixtures(self):
        for path in sorted(FIXTURES.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            exp = data["expect"]
            with self.subTest(fixture=path.name, subject=data["subject"]):
                upd = mailparse.parse_mail(msg(data["sender"], data["subject"], data["text"], data["received"]))
                if not exp["order_numbers"] and not exp["tracking_numbers"]:
                    self.assertTrue(upd is None or (not upd.order_numbers and not upd.tracking_numbers))
                    continue
                self.assertIsNotNone(upd)
                self.assertEqual(upd.order_numbers, exp["order_numbers"])
                self.assertEqual(upd.state, exp["status"])
                self.assertEqual(upd.tracking_numbers, exp["tracking_numbers"])
                names = [i.name.casefold() for i in upd.items]
                self.assertEqual(len(names), len(exp["items"]), names)
                for want in exp["items"]:
                    self.assertTrue(any(n.startswith(want.casefold()[:30]) for n in names), (want, names))


class GenericTest(unittest.TestCase):
    def test_detect_shop(self):
        self.assertEqual(mailparse.detect_shop("noreply@support.lazada.co.th"), ("lazada", "th"))
        self.assertEqual(mailparse.detect_shop("noreply@lazada.com.my"), ("lazada", "my"))
        self.assertEqual(mailparse.detect_shop("info@mail.shopee.co.id"), ("shopee", "id"))
        self.assertEqual(mailparse.detect_shop("transaction@notice.aliexpress.com"), ("aliexpress", ""))
        self.assertIsNone(mailparse.detect_shop("news@example.com"))

    def test_login_warning_ignored(self):
        self.assertIsNone(mailparse.parse_mail(msg("info@security.shopee.co.th", "กรุณาตรวจสอบ: มีการพยายามเข้าสู่ระบบด้วยบัญชีของคุณ", "Login from new device")))

    def test_aliexpress_multi_package_has_no_order(self):
        upd = mailparse.parse_mail(msg("transaction@notice.aliexpress.com", "Your 5 packages have delivery updates", "Package details\nCleared customs"))
        self.assertTrue(upd is None or (upd.order_numbers == [] and upd.tracking_numbers == []))

    def test_malaysia_domain_generic(self):
        upd = mailparse.parse_mail(msg("noreply@lazada.com.my", "Order number 2234567890123456 has been shipped",
                                       "Hi there, your order #2234567890123456 has been shipped. Tracking number: MYMPA0123456789"))
        self.assertEqual(upd.shop, "lazada")
        self.assertEqual(upd.order_numbers, ["2234567890123456"])
        self.assertEqual(upd.state, "shipped")

    def test_will_be_delivered_is_not_delivered(self):
        u = mailparse.parse_mail(msg("no-reply@lazada.co.th", "Your package is on the way",
                                     "Order number: 1143394774896610\nPackage has arrived at the delivery facility and will be delivered to you soon!"))
        self.assertNotEqual(u.state, "delivered")

    def test_price_not_order_number(self):
        upd = mailparse.parse_mail(msg("noreply@support.lazada.co.th", "Your order", "Total ฿1134287220.00 paid"))
        self.assertIsNone(upd)

    def test_shopee_thailand_sends_its_delivered_mail_as_shipped(self):
        # Shopee sends this mail in the minute the parcel arrives; there is no mail for the handover to the courier.
        order = "2612283FPRFD4C"
        u = mailparse.parse_mail(msg("info@mail.shopee.co.th", f"คำสั่งซื้อ #{order} ถูกจัดส่งแล้ว",
                                     f"คำสั่งซื้อหมายเลข #{order}\n ถูกจัดส่งแล้วเมื่อวันที่ 30/12/2026\n กรุณายืนยันและกดยอมรับสินค้าเมื่อคุณได้รับสินค้าเรียบร้อยแล้ว"))
        self.assertEqual((u.order_numbers, u.state), ([order], "delivered"))

    def test_the_same_words_from_lazada_stay_shipped(self):
        u = mailparse.parse_mail(msg("noreply@support.lazada.co.th", "คำสั่งซื้อ #1134287220096610 ถูกจัดส่งแล้ว", ""))
        self.assertEqual(u.state, "shipped")

    def test_thai_delivered_status(self):
        upd = mailparse.parse_mail(msg("noreply@support.lazada.co.th", "คำสั่งซื้อ #1134287220096610 จัดส่งสำเร็จ", "คำสั่งซื้อ #1134287220096610 จัดส่งสำเร็จ"))
        self.assertEqual(upd.state, "delivered")

    def test_two_order_numbers_in_one_mail(self):
        upd = mailparse.parse_mail(msg("noreply@support.lazada.co.th", "Your orders have been shipped",
                                       "Your order #1143392983396610 and order #1143394774896610 have been shipped. Tracking number: TH65019G0QHE2H0"))
        self.assertEqual(upd.order_numbers, ["1143392983396610", "1143394774896610"])
        self.assertEqual(upd.tracking_numbers, ["TH65019G0QHE2H0"])


if __name__ == "__main__":
    unittest.main()
