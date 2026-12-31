"""Turn a raw shop mail into plain text. Pure Python, no Home Assistant imports."""

from __future__ import annotations

import email
import html
import re
from dataclasses import dataclass, field
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

_BLOCK = {"br", "p", "div", "tr", "td", "th", "li", "table", "h1", "h2", "h3", "h4", "section"}
_SKIP = {"style", "script", "head", "title"}
_PROMO = re.compile(
    r"(?im)^\s*(Just For you|You may also like|Recommended for you|Don.t Forget to Buy|Ship to\b|See more items|"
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
    # AliExpress: orders named by the links; the text of a mail about a package does not name them.
    order_ids: list[str] = field(default_factory=list)


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.links: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "a":
            self.links += [value for key, value in attrs if key == "href" and value]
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


def _header(value: object) -> str:
    """A header as text. Python returns a Header object for one with raw 8-bit characters."""
    if not value:
        return ""
    value = str(value)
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


def _parse_html(markup: str) -> _Text:
    parser = _Text()
    parser.feed(markup)
    parser.close()
    return parser


def html_to_text(markup: str) -> str:
    return _clean("".join(_parse_html(markup).parts))


def linked_orders(links: list[str]) -> list[str]:
    """Order numbers in the tracking links of an AliExpress mail (o_ids=...), without duplicates."""
    found: list[str] = []
    for link in links:
        try:
            url = urlsplit(link.strip())
        except ValueError:
            continue
        host = (url.hostname or "").lower()
        if host != "aliexpress.com" and not host.endswith(".aliexpress.com"):
            continue
        for value in parse_qs(url.query).get("o_ids", []):
            found += [n for n in re.findall(r"(?<!\d)\d{16}(?!\d)", value) if n not in found]
    return list(dict.fromkeys(found))


def _decode(payload: bytes, charset: str | None) -> str:
    try:
        return payload.decode(charset or "utf-8", "replace")
    except LookupError:
        return payload.decode("utf-8", "replace")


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
    order_ids: list[str] = []
    part = html_part or plain_part
    if part is not None:
        payload = part.get_payload(decode=True) or b""
        body = _decode(payload, part.get_content_charset())
        if part is html_part:
            parsed = _parse_html(body)
            text, order_ids = _clean("".join(parsed.parts)), linked_orders(parsed.links)
        else:
            text = _clean(body)
    received = ""
    try:
        received = parsedate_to_datetime(_header(msg.get("Date"))).isoformat()
    except (TypeError, ValueError, IndexError):
        received = ""
    return MailMessage(
        message_id=_header(msg.get("Message-ID")),
        sender=parseaddr(_header(msg.get("From")))[1].lower(),
        subject=_header(msg.get("Subject")),
        received=received,
        text=text,
        order_ids=order_ids,
    )


def strip_promotions(text: str) -> str:
    """Cut recommendation and address blocks that follow the order part of a mail."""
    return _PROMO.sub("", text).rstrip()
