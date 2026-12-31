"""Fetch shop mails over IMAP the reliable way. Pure Python, no Home Assistant imports.

The same principle as a stand-alone mail collector: search only mails that are not marked yet,
read them with BODY.PEEK (read state untouched), and mark them only when the caller says the
result is stored. Gmail gets a label, other servers an IMAP keyword. Synchronous on purpose:
the coordinator runs it in the executor.
"""

from __future__ import annotations

import datetime
import imaplib
import logging
import re
import socket
from dataclasses import dataclass, field
from typing import Any, Callable

from .mailtext import MailMessage, parse_raw

_LOGGER = logging.getLogger(__name__)

DEFAULT_LABEL = "Kurir/Processed"
KEYWORD = "$KurirDone"
_SEP = "\x00"
_JOIN = "\x01"
_STORE_BATCH = 500


class MailAuthError(Exception):
    """Login refused (wrong user or app password)."""


class MailConnectionError(Exception):
    """Server not reachable, folder missing or protocol error."""


@dataclass
class MailboxConfig:
    """One mailbox with one or more folders."""

    id: str
    host: str
    port: int
    user: str
    password: str
    folders: list[str] = field(default_factory=list)
    done_label: str = DEFAULT_LABEL


def _quote(folder: str) -> str:
    return '"' + folder.replace("\\", "\\\\").replace('"', '\\"') + '"'


def gmail_label_query(label: str) -> str:
    """Gmail search name of a label: lower case, '/' and spaces become '-'."""
    return re.sub(r"[/ ]", "-", label.strip().lower())


SOCKET_TIMEOUT = 60


def default_client_factory(host: str, port: int) -> Any:
    """IMAP over TLS with a socket timeout, so a silent server cannot hang a worker thread."""
    return imaplib.IMAP4_SSL(host, port, timeout=SOCKET_TIMEOUT)


class MailboxFetcher:
    """Reads pending shop mails from the folders of one mailbox."""

    def __init__(self, config: MailboxConfig, client_factory: Callable[[str, int], Any] = default_client_factory) -> None:
        self.config = config
        self._factory = client_factory
        self.is_gmail = False

    # ----------------------------------------------------------- connection

    def _connect(self) -> Any:
        try:
            client = self._factory(self.config.host, self.config.port)
        except (OSError, socket.timeout, imaplib.IMAP4.error) as err:
            raise MailConnectionError(str(err)) from err
        try:
            client.login(self.config.user, self.config.password)
        except imaplib.IMAP4.error as err:
            raise MailAuthError(str(err)) from err
        except OSError as err:
            raise MailConnectionError(str(err)) from err
        caps = getattr(client, "capabilities", ()) or ()
        self.is_gmail = any((c.decode() if isinstance(c, bytes) else c).upper() == "X-GM-EXT-1" for c in caps)
        return client

    @staticmethod
    def _close(client: Any) -> None:
        try:
            client.logout()
        except Exception:  # noqa: BLE001 - closing must never fail the run
            pass

    def _select(self, client: Any, folder: str, readonly: bool) -> str:
        """Open a folder. Returns its UIDVALIDITY: mail numbers only count as long as it stays the same."""
        typ, _ = client.select(_quote(folder), readonly=readonly)
        if typ != "OK":
            raise MailConnectionError(f"Folder not found: {folder}")
        value = (client.response("UIDVALIDITY")[1] or [b""])[0] if hasattr(client, "response") else b""
        return value.decode() if isinstance(value, bytes) else str(value or "")

    def _search(self, client: Any, days: int, today: datetime.date) -> list[str]:
        if self.is_gmail:
            # Only shop mails, so that an inbox folder can be read too without labelling every mail.
            query = f'"{{from:lazada from:shopee from:aliexpress}} -label:{gmail_label_query(self.config.done_label)} newer_than:{days}d"'
            typ, data = client.uid("SEARCH", "X-GM-RAW", query)
        else:
            since = (today - datetime.timedelta(days=days)).strftime("%d-%b-%Y")
            typ, data = client.uid("SEARCH", "UNKEYWORD", KEYWORD, "SINCE", since)
        if typ != "OK":
            raise MailConnectionError("Search failed")
        raw = data[0] if data else b""
        raw = raw.decode() if isinstance(raw, bytes) else (raw or "")
        return sorted(raw.split(), key=int)

    # ----------------------------------------------------------- public API

    def list_folders(self) -> list[str]:
        client = self._connect()
        try:
            typ, data = client.list()
            if typ != "OK":
                raise MailConnectionError("Cannot list folders")
            out: list[str] = []
            for line in data or []:
                text = line.decode(errors="replace") if isinstance(line, bytes) else str(line)
                m = re.search(r'"((?:[^"\\]|\\.)*)"\s*$', text) or re.search(r"(\S+)\s*$", text)
                if m and "\\Noselect" not in text:
                    out.append(m.group(1).replace('\\"', '"'))
            return out
        finally:
            self._close(client)

    def fetch_pending(self, max_per_folder: int = 25, days: int = 30, today: datetime.date | None = None) -> list[tuple[str, bytes, MailMessage]]:
        """Unmarked mails of all folders, oldest first. Same Message-ID in several folders: one row, one handle for all copies."""
        today = today or datetime.date.today()
        client = self._connect()
        rows: list[list] = []
        by_id: dict[str, list] = {}
        try:
            for folder in self.config.folders:
                validity = self._select(client, folder, readonly=True)
                for uid in self._search(client, days, today)[:max_per_folder]:
                    typ, data = client.uid("FETCH", uid, "(BODY.PEEK[])")
                    if typ != "OK" or not data or not isinstance(data[0], tuple):
                        continue
                    raw = data[0][1]
                    try:
                        msg = parse_raw(raw)
                    except Exception as err:  # noqa: BLE001 - one unreadable mail must not stop all others
                        _LOGGER.warning("Kurir cannot read mail %s in %s: %s", uid, folder, err)
                        msg = MailMessage(message_id="", sender="", subject="", received="", text="")
                    handle = f"{folder}{_SEP}{uid}{_SEP}{validity}"
                    key = msg.message_id
                    if key and key in by_id:
                        by_id[key][0] += _JOIN + handle
                        continue
                    row = [handle, raw, msg]
                    rows.append(row)
                    if key:
                        by_id[key] = row
        except (OSError, imaplib.IMAP4.abort) as err:
            raise MailConnectionError(str(err)) from err
        finally:
            self._close(client)
        return [(r[0], r[1], r[2]) for r in rows]

    def mark_done(self, handles: list[str]) -> None:
        """Mark the given mails as processed (Gmail label or IMAP keyword)."""
        per_folder: dict[tuple[str, str], list[str]] = {}
        for handle in handles:
            for part in handle.split(_JOIN):
                folder, uid, *validity = part.split(_SEP)
                per_folder.setdefault((folder, validity[0] if validity else ""), []).append(uid)
        if not per_folder:
            return
        client = self._connect()
        try:
            for (folder, validity), uids in per_folder.items():
                if self._select(client, folder, readonly=False) != validity and validity:
                    # The server has numbered the folder anew: read the mails again instead of marking others.
                    continue
                for i in range(0, len(uids), _STORE_BATCH):
                    self._store(client, ",".join(uids[i : i + _STORE_BATCH]))
        except (OSError, imaplib.IMAP4.abort) as err:
            raise MailConnectionError(str(err)) from err
        finally:
            self._close(client)

    def mark_all_done(self, days: int = 30, today: datetime.date | None = None) -> int:
        """Bootstrap 'only new mails from now on': mark every pending mail without reading it."""
        today = today or datetime.date.today()
        client = self._connect()
        count = 0
        try:
            for folder in self.config.folders:
                self._select(client, folder, readonly=False)
                uids = self._search(client, days, today)
                for i in range(0, len(uids), _STORE_BATCH):
                    self._store(client, ",".join(uids[i : i + _STORE_BATCH]))
                count += len(uids)
        finally:
            self._close(client)
        return count

    def _store(self, client: Any, uid_set: str) -> None:
        if self.is_gmail:
            typ, _ = client.uid("STORE", uid_set, "+X-GM-LABELS", f'("{self.config.done_label}")')
        else:
            typ, _ = client.uid("STORE", uid_set, "+FLAGS", f"({KEYWORD})")
        if typ != "OK":
            raise MailConnectionError("Marking failed")


FAILS_FOR_ISSUE = 3


@dataclass
class MailboxHealth:
    """State of one mailbox for its sensor and the repair issue."""

    state: str = "unknown"
    last_ok: str = ""
    last_error: str = ""
    fails: int = 0
    today: int = 0
    day: str = ""

    def success(self, when: str, processed: int, day: str) -> None:
        if day != self.day:
            self.day, self.today = day, 0
        self.state, self.last_ok, self.last_error, self.fails = "ok", when, "", 0
        self.today += processed

    def failure(self, kind: str, message: str) -> bool:
        """Record a failed run. True exactly when the failure count reaches the issue threshold."""
        self.state, self.last_error = kind, message[:200]
        self.fails += 1
        return self.fails == FAILS_FOR_ISSUE

    def as_dict(self) -> dict:
        return {"state": self.state, "last_ok": self.last_ok, "last_error": self.last_error, "fails": self.fails, "today": self.today}
