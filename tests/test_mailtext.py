"""MIME mail to plain text."""

import unittest
from email.message import EmailMessage

from _loader import load

mailtext = load("mailtext")["mailtext"]


def build(html: str, subject: str = "คำสั่งซื้อ #261213SB30VUW8 ถูกจัดส่งแล้ว", plain: str | None = None) -> bytes:
    msg = EmailMessage()
    msg["From"] = "Shopee <info@mail.shopee.co.th>"
    msg["To"] = "someone@example.com"
    msg["Subject"] = subject
    msg["Date"] = "Tue, 16 Dec 2026 10:05:00 +0700"
    msg["Message-ID"] = "<abc123@mail.shopee.co.th>"
    msg.set_content(plain or "plain fallback")
    msg.add_alternative(html, subtype="html")
    return msg.as_bytes()


class MailTextTest(unittest.TestCase):
    def test_html_mail_to_text(self):
        raw = build("<html><head><style>p{}</style></head><body><table><tr><td>หมายเลขคำสั่งซื้อ:</td><td>#261213SB30VUW8</td></tr></table>"
                    "<p>Track <a href='https://x.example/y'>here</a>&nbsp;now</p></body></html>")
        msg = mailtext.parse_raw(raw)
        self.assertEqual(msg.subject, "คำสั่งซื้อ #261213SB30VUW8 ถูกจัดส่งแล้ว")
        self.assertEqual(msg.sender, "info@mail.shopee.co.th")
        self.assertIn("หมายเลขคำสั่งซื้อ:\n#261213SB30VUW8", msg.text)
        self.assertIn("Track here now", msg.text)
        self.assertNotIn("https://", msg.text)
        self.assertNotIn("p{}", msg.text)
        self.assertTrue(msg.received.startswith("2026-12-16T10:05:00"))

    def test_plain_only(self):
        msg = EmailMessage()
        msg["From"] = "x@notice.aliexpress.com"
        msg["Subject"] = "Order 3078418831546831: order shipped"
        msg.set_content("Your order 3078418831546831 has shipped")
        out = mailtext.parse_raw(msg.as_bytes())
        self.assertIn("3078418831546831 has shipped", out.text)
        self.assertEqual(out.message_id, "")

    def test_promotions_cut(self):
        text = "Order #1 delivered\nJust For you\nOther product ฿80"
        self.assertEqual(mailtext.strip_promotions(text), "Order #1 delivered")
        self.assertEqual(mailtext.strip_promotions("Ship to\nAddress\nPrices, deals"), "")

    def test_message_id_kept(self):
        self.assertEqual(mailtext.parse_raw(build("<p>x</p>")).message_id, "<abc123@mail.shopee.co.th>")


if __name__ == "__main__":
    unittest.main()
