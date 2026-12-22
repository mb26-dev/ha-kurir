"""IMAP fetcher: label/keyword search, peek only, mark only on request, dedupe, errors."""

import datetime
import imaplib
import unittest
from email.message import EmailMessage

from _loader import load

imap = load("mailtext", "imap_source")["imap_source"]


def raw_mail(subject, mid):
    msg = EmailMessage()
    msg["From"] = "noreply@support.lazada.co.th"
    msg["Subject"] = subject
    msg["Message-ID"] = mid
    msg["Date"] = "Sat, 20 Dec 2026 10:00:00 +0700"
    msg.set_content("body")
    return msg.as_bytes()


class FakeImap:
    """Records commands; folders map to {uid: raw}."""

    def __init__(self, folders, gmail=True, fail_login=False):
        self.folders = folders
        self.capabilities = ("IMAP4REV1", "X-GM-EXT-1") if gmail else ("IMAP4REV1",)
        self.fail_login = fail_login
        self.log = []
        self.current = None

    def login(self, user, password):
        self.log.append(("LOGIN", user))
        if self.fail_login:
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")
        return "OK", [b""]

    def list(self):
        return "OK", [f'(\\HasNoChildren) "/" "{name}"'.encode() for name in self.folders]

    def select(self, mailbox, readonly=False):
        self.current = mailbox.strip('"')
        self.log.append(("SELECT", self.current, readonly))
        return "OK", [str(len(self.folders.get(self.current, {}))).encode()]

    def uid(self, command, *args):
        self.log.append((command.upper(), self.current) + args)
        box = self.folders[self.current]
        if command.upper() == "SEARCH":
            return "OK", [" ".join(str(u) for u in sorted(box)).encode()]
        if command.upper() == "FETCH":
            u = int(args[0])
            return "OK", [(f"{u} (UID {u} BODY[] {{1}}".encode(), box[u]), b")"]
        return "OK", [b""]

    def logout(self):
        self.log.append(("LOGOUT",))


def fetcher(fake, folders=("Privat/Delivery",)):
    cfg = imap.MailboxConfig(id="mb", host="imap.gmail.com", port=993, user="u@example.com", password="pw", folders=list(folders))
    return imap.MailboxFetcher(cfg, client_factory=lambda host, port: fake)


TODAY = datetime.date(2026, 12, 20)


class ImapTest(unittest.TestCase):
    def test_gmail_search_uses_label(self):
        fake = FakeImap({"Privat/Delivery": {}})
        fetcher(fake).fetch_pending(today=TODAY)
        search = [c for c in fake.log if c[0] == "SEARCH"][0]
        # Only shop mails: an inbox folder must not get every mail labelled or block the queue.
        self.assertEqual(
            search[2:], ("X-GM-RAW", '"{from:lazada from:shopee from:aliexpress} -label:kurir-processed newer_than:30d"')
        )

    def test_generic_search_uses_keyword(self):
        fake = FakeImap({"INBOX": {}}, gmail=False)
        fetcher(fake, ["INBOX"]).fetch_pending(today=TODAY)
        search = [c for c in fake.log if c[0] == "SEARCH"][0]
        self.assertEqual(search[2:], ("UNKEYWORD", "$KurirDone", "SINCE", "20-Nov-2026"))

    def test_peek_only_and_readonly_until_marking(self):
        fake = FakeImap({"Privat/Delivery": {1: raw_mail("a", "<a@x>")}})
        rows = fetcher(fake).fetch_pending(today=TODAY)
        self.assertEqual(len(rows), 1)
        fetches = [c for c in fake.log if c[0] == "FETCH"]
        self.assertEqual(fetches[0][3], "(BODY.PEEK[])")
        self.assertFalse([c for c in fake.log if c[0] == "STORE"])
        self.assertTrue(all(c[2] for c in fake.log if c[0] == "SELECT"))

    def test_mark_done_gmail_label(self):
        fake = FakeImap({"Privat/Delivery": {7: raw_mail("a", "<a@x>")}})
        f = fetcher(fake)
        handle = f.fetch_pending(today=TODAY)[0][0]
        f.mark_done([handle])
        store = [c for c in fake.log if c[0] == "STORE"][0]
        self.assertEqual(store[1:], ("Privat/Delivery", "7", "+X-GM-LABELS", '("Kurir/Processed")'))
        self.assertIn(("SELECT", "Privat/Delivery", False), fake.log)

    def test_mark_done_keyword(self):
        fake = FakeImap({"INBOX": {3: raw_mail("a", "<a@x>")}}, gmail=False)
        f = fetcher(fake, ["INBOX"])
        f.mark_done([h for h, _r, _m in f.fetch_pending(today=TODAY)])
        store = [c for c in fake.log if c[0] == "STORE"][0]
        self.assertEqual(store[1:], ("INBOX", "3", "+FLAGS", "($KurirDone)"))

    def test_two_folders_dedupe_message_id(self):
        fake = FakeImap({"Lazada": {1: raw_mail("a", "<same@x>")}, "Shops": {9: raw_mail("a", "<same@x>")}}, gmail=False)
        f = fetcher(fake, ["Lazada", "Shops"])
        rows = f.fetch_pending(today=TODAY)
        self.assertEqual(len(rows), 1)
        f.mark_done([rows[0][0]])
        stores = sorted(c[1:3] for c in fake.log if c[0] == "STORE")
        self.assertEqual(stores, [("Lazada", "1"), ("Shops", "9")])

    def test_auth_error_raised(self):
        with self.assertRaises(imap.MailAuthError):
            fetcher(FakeImap({}, fail_login=True)).fetch_pending(today=TODAY)

    def test_connection_error_raised(self):
        def boom(host, port):
            raise OSError("unreachable")
        cfg = imap.MailboxConfig(id="mb", host="x", port=993, user="u", password="p", folders=["INBOX"])
        with self.assertRaises(imap.MailConnectionError):
            imap.MailboxFetcher(cfg, client_factory=boom).fetch_pending(today=TODAY)

    def test_oldest_first_and_limit(self):
        box = {u: raw_mail(f"m{u}", f"<{u}@x>") for u in range(1, 31)}
        rows = fetcher(FakeImap({"Privat/Delivery": box})).fetch_pending(max_per_folder=25, today=TODAY)
        self.assertEqual([r[2].subject for r in rows][:2], ["m1", "m2"])
        self.assertEqual(len(rows), 25)

    def test_list_folders(self):
        self.assertEqual(fetcher(FakeImap({"INBOX": {}, "Privat/Delivery": {}})).list_folders(), ["INBOX", "Privat/Delivery"])


if __name__ == "__main__":
    unittest.main()


class HealthTest(unittest.TestCase):
    def test_issue_after_three_failures_and_cleared_on_success(self):
        h = imap.MailboxHealth()
        self.assertFalse(h.failure("error", "timeout"))
        self.assertFalse(h.failure("error", "timeout"))
        self.assertTrue(h.failure("error", "timeout"))
        self.assertFalse(h.failure("error", "timeout"))
        self.assertEqual(h.state, "error")
        self.assertEqual(h.fails, 4)
        h.success("2026-12-20T10:00:00+07:00", processed=2, day="2026-12-20")
        self.assertEqual((h.state, h.fails, h.today, h.last_error), ("ok", 0, 2, ""))
        h.success("2026-12-20T10:01:00+07:00", processed=1, day="2026-12-20")
        self.assertEqual(h.today, 3)
        h.success("2026-12-21T00:01:00+07:00", processed=1, day="2026-12-21")
        self.assertEqual(h.today, 1)

    def test_auth_failure_state(self):
        h = imap.MailboxHealth()
        h.failure("auth_failed", "AUTHENTICATIONFAILED")
        self.assertEqual(h.state, "auth_failed")
        self.assertEqual(h.as_dict()["last_error"], "AUTHENTICATIONFAILED")


class DefaultClientTest(unittest.TestCase):
    def test_default_client_has_socket_timeout(self):
        seen = {}

        def fake_ssl(host, port, **kw):
            seen.update(kw, host=host, port=port)
            return object()

        orig = imap.imaplib.IMAP4_SSL
        imap.imaplib.IMAP4_SSL = fake_ssl
        try:
            imap.default_client_factory("imap.example.com", 993)
        finally:
            imap.imaplib.IMAP4_SSL = orig
        self.assertEqual(seen["timeout"], imap.SOCKET_TIMEOUT)
        self.assertLessEqual(imap.SOCKET_TIMEOUT, 60)
