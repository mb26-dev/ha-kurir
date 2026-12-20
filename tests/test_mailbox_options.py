"""Mailbox entries in the options: stable ids, add/replace/remove without touching the others."""

import unittest

from _loader import load

mo = load("mailbox_options")["mailbox_options"]


def box(user, host="imap.gmail.com", folders=("INBOX",)):
    return {"host": host, "port": 993, "user": user, "password": "x", "folders": list(folders)}


class MailboxOptionsTest(unittest.TestCase):
    def test_id_from_user_and_host(self):
        self.assertEqual(mo.mailbox_id("Me.Shop@gmail.com", "imap.gmail.com"), "me_shop_gmail_com")
        self.assertEqual(mo.mailbox_id("me@x.com", "mail.other.net"), "me_x_com_mail_other_net")

    def test_upsert_adds_and_replaces_by_id(self):
        boxes = mo.upsert_mailbox([], box("a@gmail.com"))
        boxes = mo.upsert_mailbox(boxes, box("b@gmail.com", folders=("Shop", "Lazada", "Shopee")))
        self.assertEqual([b["id"] for b in boxes], ["a_gmail_com", "b_gmail_com"])
        boxes = mo.upsert_mailbox(boxes, box("a@gmail.com", folders=("Orders",)))
        self.assertEqual(len(boxes), 2)
        self.assertEqual(boxes[0]["folders"], ["Orders"])
        self.assertEqual(boxes[1]["folders"], ["Shop", "Lazada", "Shopee"])

    def test_remove(self):
        boxes = mo.upsert_mailbox(mo.upsert_mailbox([], box("a@gmail.com")), box("b@gmail.com"))
        self.assertEqual([b["id"] for b in mo.remove_mailbox(boxes, "a_gmail_com")], ["b_gmail_com"])

    def test_folder_choices_skip_unselectable_gmail_roots(self):
        folders = ["INBOX", "[Gmail]", "[Gmail]/All Mail", "Privat/Delivery", "[Gmail]/Spam"]
        self.assertEqual(mo.folder_choices(folders), ["INBOX", "Privat/Delivery", "[Gmail]/All Mail", "[Gmail]/Spam"])


if __name__ == "__main__":
    unittest.main()


class FolderNameTest(unittest.TestCase):
    def test_modified_utf7_is_decoded_for_display(self):
        self.assertEqual(mo.folder_label("Eink&AOQ-ufe"), "Einkäufe")
        self.assertEqual(mo.folder_label("&DgoOSQ4tDhsOGw40DkkOBw-"), "ช้อปปิ้ง")
        self.assertEqual(mo.folder_label("Privat/Delivery"), "Privat/Delivery")
        self.assertEqual(mo.folder_label("A&-B"), "A&B")
        self.assertEqual(mo.folder_label("broken&%%-"), "broken&%%-")
