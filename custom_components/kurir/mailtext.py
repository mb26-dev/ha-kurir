"""Turn a raw shop mail into plain text. Pure Python, no Home Assistant imports."""

from __future__ import annotations

import email
import html
import re
from dataclasses import dataclass
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser

_BLOCK = {"br", "p", "div", "tr", "td", "th", "li", "table", "h1", "h2", "h3", "h4", "section"}
_SKIP = {"style", "script", "head", "title"}
_PROMO = re.compile(
    r"(?im)^\s*(Just For you|You may also like|Recommended for you|Don.t Forget to Buy|Ship to|See more items|"
    r"Prices, deals and availability).*",
    re.S,
)


@dataclass
class MailMessage:
    """A shop mail reduced to what the parsers need."""

    message_id: str
    sender: str
    subject: str
    received: str
    text: str


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in _SKIP:
            self.skip += 1
        elif tag in _BLOCK:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP and self.skip:
            self.skip -= 1
        elif tag in _BLOCK:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self.skip:
            self.parts.append(data)


def _header(value: str | None) -> str:
    if not value:
        return ""
    try:
        return str(make_header(decode_header(value))).replace("\r", "").replace("\n", " ").strip()
    except (ValueError, LookupError):
        return value.strip()


def _clean(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"[ \t\u00a0\u200c\u200b]+", " ", text)
    lines = [line.strip() for line in text.replace("\r", "").split("\n")]
    return "\n".join(line for line in lines if line)


def html_to_text(markup: str) -> str:
    parser = _Text()
    parser.feed(markup)
    parser.close()
    return _clean("".join(parser.parts))


def parse_raw(raw: bytes) -> MailMessage:
    """Headers decoded (RFC 2047), body as text: HTML preferred, plain text as fallback."""
    msg = email.message_from_bytes(raw)
    html_part = plain_part = None
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype == "text/html" and html_part is None:
            html_part = part
        elif ctype == "text/plain" and plain_part is None:
            plain_part = part
    text = ""
    part = html_part or plain_part
    if part is not None:
        payload = part.get_payload(decode=True) or b""
        body = payload.decode(part.get_content_charset() or "utf-8", "replace")
        text = html_to_text(body) if part is html_part else _clean(body)
    received = ""
    try:
        received = parsedate_to_datetime(msg.get("Date", "")).isoformat()
    except (TypeError, ValueError):
        received = ""
    return MailMessage(
        message_id=(msg.get("Message-ID") or "").strip(),
        sender=parseaddr(_header(msg.get("From")))[1].lower(),
        subject=_header(msg.get("Subject")),
        received=received,
        text=text,
    )


def strip_promotions(text: str) -> str:
    """Cut recommendation and address blocks that follow the order part of a mail."""
    return _PROMO.sub("", text).rstrip()
