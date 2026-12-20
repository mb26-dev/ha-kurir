"""Mailbox entries in the Kurir options. Pure Python, no Home Assistant imports."""

from __future__ import annotations

import base64
import re

GMAIL_HOST = "imap.gmail.com"


def mailbox_id(user: str, host: str) -> str:
    """Stable id of a mailbox; the host is left out for Gmail to keep ids short."""
    raw = user if host.lower() == GMAIL_HOST else f"{user}_{host}"
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_")


def upsert_mailbox(boxes: list[dict], box: dict) -> list[dict]:
    """Add a mailbox, or replace the one with the same id, keeping the order."""
    new = dict(box, id=box.get("id") or mailbox_id(box["user"], box["host"]))
    out = [dict(b) for b in boxes]
    for i, old in enumerate(out):
        if old.get("id") == new["id"]:
            out[i] = new
            return out
    out.append(new)
    return out


def remove_mailbox(boxes: list[dict], box_id: str) -> list[dict]:
    return [dict(b) for b in boxes if b.get("id") != box_id]


def folder_choices(folders: list[str]) -> list[str]:
    """Folders a user can pick: INBOX first, then own folders, then system folders; bare [Gmail] is not selectable."""
    picks = [f for f in folders if f and f != "[Gmail]"]
    inbox = [f for f in picks if f.upper() == "INBOX"]
    system = sorted(f for f in picks if f.startswith("[Gmail]/"))
    own = sorted(f for f in picks if f not in inbox and f not in system)
    return inbox + own + system


def folder_label(name: str) -> str:
    """Readable folder name: IMAP folder names are modified UTF-7 (RFC 3501 5.1.3)."""
    out: list[str] = []
    i = 0
    try:
        while i < len(name):
            ch = name[i]
            if ch != "&":
                out.append(ch)
                i += 1
                continue
            end = name.index("-", i)
            chunk = name[i + 1 : end]
            if not chunk:
                out.append("&")
            else:
                b64 = chunk.replace(",", "/")
                b64 += "=" * (-len(b64) % 4)
                out.append(base64.b64decode(b64, validate=True).decode("utf-16-be"))
            i = end + 1
    except (ValueError, UnicodeDecodeError):
        return name
    return "".join(out)
