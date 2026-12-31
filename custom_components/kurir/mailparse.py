"""Read Lazada, Shopee and AliExpress notification mails. Pure Python, no Home Assistant imports.

Templates are kept per shop and country. The generic template of a shop works for every country
(English wording, the shop's number formats); a country template only adds local-language phrases.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .carriers import DELIVERED_PHRASES, find_tracking_numbers, normalize_tracking_number
from .mailtext import MailMessage, strip_promotions
from .orders import OrderItem, OrderUpdate

# The shops' own domains (shopee.co.th, lazada.com.my, lazada.sg, aliexpress.com) and their subdomains; group 2 is the country.
_SHOP_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)*(lazada|shopee|aliexpress)\.(?:com|(?:(?:co|com)\.)?([a-z]{2}))$")

# Order numbers are only taken right after an order label, so prices or phone numbers never count.
_ORDER_LABEL = r"(?:order(?:\s*(?:number|no\.?|id))?|คำสั่งซื้อ(?:หมายเลข)?|หมายเลขคำสั่งซื้อ|pesanan|đơn hàng)"
ORDER_NUMBER_RX: dict[str, re.Pattern] = {
    "lazada": re.compile(rf"(?i){_ORDER_LABEL}\s*[:#]?\s*#?\s*(\d{{15,16}})(?!\d)"),
    "shopee": re.compile(r"#\s*(\d{6}[0-9A-Z]{8})\b"),
    "aliexpress": re.compile(r"(?i)^order\s+(\d{16})\b"),
}
_TRACKING_LABEL = re.compile(r"(?i)(?:tracking\s*(?:number|no\.?|id)|หมายเลขพัสดุ|เลขพัสดุ)\s*[:#]?\s*([A-Z0-9]{8,24})\b")
_ALI_PACKAGE = re.compile(r"(?i)^package\s+([A-Z0-9]{8,24})\b")


@dataclass
class ShopTemplate:
    """Status phrases of one shop (and country). Checked in the order of `states`."""

    states: list[tuple[str, re.Pattern]]
    use_text: bool = True


def _rx(*phrases: str) -> re.Pattern:
    return re.compile("(?i)" + "|".join(phrases))


_GENERIC_STATES = [
    ("cancelled", _rx(r"\bcancell?ed\b", r"\bcancellation\b", r"order (?:has been )?closed")),
    ("returned", _rx(r"has been returned", r"return (?:request )?(?:has been )?completed", r"refund(?:ed| completed)")),
    ("delivered", _rx(*DELIVERED_PHRASES)),
    ("failed_attempt", _rx(r"failed delivery", r"delivery (?:attempt )?(?:was )?unsuccessful", r"unable to deliver")),
    ("out_for_delivery", _rx(r"out for delivery", r"\bbeing delivered\b", r"will attempt to deliver", r"on (?:its|the) way to you")),
    ("in_transit", _rx(r"in transit", r"delivery facility", r"on (?:its|the) way\b", r"sorting cent(?:er|re)", r"customs", r"import clearance", r"local carrier", r"departure region",
                       r"country/region", r"has an update")),
    ("shipped", _rx(r"(?:has|have) been shipped", r"successfully shipped", r"has shipped", r"order shipped", r"handed over", r"left (?:the )?warehouse",
                    r"collected by the carrier")),
    ("packed", _rx(r"\bpacked\b", r"ready to ship", r"being packed")),
    ("ordered", _rx(r"received your order", r"has been confirmed", r"order confirmed", r"thank you for your purchase", r"order placed",
                    r"payment (?:has been )?confirmed")),
]

_TH_STATES = [
    ("cancelled", _rx(r"ยกเลิก")),
    ("returned", _rx(r"คืนเงินเรียบร้อย", r"คืนสินค้าเรียบร้อย")),
    ("delivered", _rx(r"จัดส่งสำเร็จ", r"ได้รับรายการสินค้า.*แล้วหรือยัง", r"พัสดุถูกจัดส่งเรียบร้อยแล้ว")),
    ("failed_attempt", _rx(r"จัดส่งไม่สำเร็จ")),
    ("out_for_delivery", _rx(r"กำลังนำส่ง", r"พนักงานกำลังจัดส่ง")),
    ("shipped", _rx(r"ถูกจัดส่งแล้ว")),
    ("packed", _rx(r"เตรียมจัดส่ง")),
    ("ordered", _rx(r"ยืนยันการชำระเงิน", r"ได้รับคำสั่งซื้อ")),
]


# Shopee Thailand writes "order #... has been shipped" when the parcel has been delivered: the mail comes in the minute
# of the delivery and asks to confirm the receipt. Shopee sends no mail when the seller hands the parcel over.
_SHOPEE_TH_STATES = [("delivered", _rx(r"คำสั่งซื้อ(?:หมายเลข)?\s*#\s*[0-9A-Z]{14}\s*ถูกจัดส่งแล้ว")), *_TH_STATES]


def _merge(local: list, generic: list) -> list:
    order = [s for s, _ in generic]
    by_state = {s: [p] for s, p in generic}
    for s, p in local:
        by_state.setdefault(s, []).insert(0, p)
    return [(s, p) for s in order for p in by_state[s]]


TEMPLATES: dict[tuple[str, str], ShopTemplate] = {
    ("lazada", ""): ShopTemplate(_GENERIC_STATES),
    ("shopee", ""): ShopTemplate(_GENERIC_STATES),
    ("aliexpress", ""): ShopTemplate(_GENERIC_STATES, use_text=False),
    ("lazada", "th"): ShopTemplate(_merge(_TH_STATES, _GENERIC_STATES)),
    ("shopee", "th"): ShopTemplate(_merge(_SHOPEE_TH_STATES, _GENERIC_STATES)),
}


def detect_shop(sender: str) -> tuple[str, str] | None:
    """(shop, country) from the sender address, e.g. ('lazada', 'th'); AliExpress has no country."""
    name, at, domain = (sender or "").strip().lower().rstrip(">").rpartition("@")
    m = _SHOP_DOMAIN.match(domain) if name and at else None
    if not m:
        return None
    return (m.group(1), "" if m.group(1) == "aliexpress" else m.group(2) or "")


def _state(template: ShopTemplate, subject: str, text: str) -> str:
    def first(value: str) -> str:
        for state, pattern in template.states:
            if pattern.search(value):
                return state
        return ""

    subj = first(subject)
    if not template.use_text:
        return subj
    body = first(text[:2500])
    # Lazada titles a delivery mail "has been successfully shipped"; the text says "fully delivered".
    if body == "delivered" and subj in ("", "shipped"):
        return "delivered"
    return subj or body


def _order_numbers(shop: str, subject: str, text: str) -> list[str]:
    rx = ORDER_NUMBER_RX[shop]
    sources = [subject] if shop == "aliexpress" else [subject, text]
    found: list[str] = []
    for src in sources:
        for m in rx.finditer(src):
            if m.group(1) not in found:
                found.append(m.group(1))
    return found


def _tracking_numbers(shop: str, subject: str, text: str) -> list[str]:
    found: list[str] = []
    if shop == "aliexpress":
        m = _ALI_PACKAGE.search(subject)
        if m:
            found.append(normalize_tracking_number(m.group(1)))
        return found
    for m in _TRACKING_LABEL.finditer(text):
        tn = normalize_tracking_number(m.group(1))
        if tn not in found and not tn.isdigit():
            found.append(tn)
    for tn, _carrier in find_tracking_numbers(text):
        if tn not in found:
            found.append(tn)
    return found


_LAZADA_ITEM = re.compile(r"(?m)^([^\n]{6,})\n(?:THB|฿|RM|Rp|₱|₫|S\$)\s?[\d.,]+\n(?:Quantity|จำนวน)")
_SHOPEE_ITEM = re.compile(r"(?m)^\s*\d+\.\s*\n?\s*([^\n]{6,})")


def _items(shop: str, text: str) -> list[OrderItem]:
    if shop == "lazada":
        names = _LAZADA_ITEM.findall(text)
    elif shop == "shopee":
        names = _SHOPEE_ITEM.findall(text)
    else:
        names = []
    out: list[OrderItem] = []
    seen: set[str] = set()
    for raw in names:
        name = raw.strip()[:200]
        if name.casefold() not in seen:
            seen.add(name.casefold())
            out.append(OrderItem(name=name, name_original=name))
    return out


def parse_mail(msg: MailMessage) -> OrderUpdate | None:
    """OrderUpdate for a shop mail, or None when it carries no order/tracking number or no status."""
    found = detect_shop(msg.sender)
    if not found:
        return None
    shop, country = found
    template = TEMPLATES.get((shop, country)) or TEMPLATES[(shop, "")]
    text = strip_promotions(msg.text or "")
    subject = (msg.subject or "").strip()
    state = _state(template, subject, text)
    if not state:
        return None
    numbers = _order_numbers(shop, subject, text)
    tracking = _tracking_numbers(shop, subject, text)
    if shop == "aliexpress" and tracking and not numbers:
        # "Package 8649... is out for delivery": only the links tell which orders are in it.
        numbers = list(msg.order_ids)
    if not numbers and not tracking:
        return None
    return OrderUpdate(
        shop=shop,
        order_numbers=numbers,
        state=state,
        source="mail",
        time=msg.received,
        items=_items(shop, text) if numbers else [],
        tracking_numbers=tracking,
        placed_at=msg.received if state == "ordered" else "",
    )
