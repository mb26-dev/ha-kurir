"""Results of the Kurir Companion app and shop pushes, turned into order updates.

Pure Python, no Home Assistant imports. Orders are only created or matched by order number;
a tracking number only updates the parcel it names.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import re
from typing import Any

from .carriers import PICKUP, find_tracking_numbers, is_reference, normalize_tracking_number, pickup_failed
from .const import ORDER_FINAL
from .mailparse import _GENERIC_STATES, _TH_STATES
from .orders import OrderBook, OrderItem, OrderUpdate

_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_TIME_LINE = re.compile(r"^(\d{1,2})\s+([A-Za-z]{3})[a-z]*\.?(?:\s+(\d{4}))?,?\s+(\d{1,2}):(\d{2})$")
_PLACE = re.compile(r"\[([^\[\]]+)\]\s*$")
_ORDER_NO = re.compile(r"(?:order\s*(?:no\.?|number|id|#)|หมายเลขคำสั่งซื้อ|เลขที่คำสั่งซื้อ)\s*[:#]?\s*#?((?=[0-9A-Z]*\d)[0-9A-Z]{14,20})\b", re.I)
_HEADERS = ("delivery detail", "tracking detail", "รายละเอียดการจัดส่ง", "ข้อมูลการจัดส่ง")

# Order states the companion reports, as parcel statuses for the courier timeline.
ORDER_TO_PARCEL = {
    "ordered": "pending",
    "packed": "packed",
    "shipped": "in_transit",
    "in_transit": "in_transit",
    "out_for_delivery": "out_for_delivery",
    "failed_attempt": "failed_attempt",
    "delivered": "delivered",
    "returned": "returned",
}
_PARCEL_NEWS = ("delivered", "failed_attempt", "out_for_delivery", "returned")
_NUMBER = re.compile(r"[0-9A-Z]{12,20}")


def classify(text: str) -> str:
    """Order state named in a short text (English or Thai), '' when none."""
    for state, rx in _TH_STATES + _GENERIC_STATES:
        if rx.search(text or ""):
            return state
    return ""


def _when(day: str, mon: str, year: str | None, hh: str, mm: str, now: datetime) -> str:
    month = _MONTHS.get(mon.lower()[:3])
    if not month:
        return ""
    # Without a year: the latest one in which the date has already come (a scan abroad may be some hours ahead).
    latest = now.replace(tzinfo=None) + timedelta(days=2)
    for y in [int(year)] if year else range(now.year + 1, now.year - 5, -1):
        try:
            when = datetime(y, month, int(day), int(hh), int(mm))
        except ValueError:
            continue
        if year or when <= latest:
            return when.isoformat()
    return ""


def _with_zone(value: str, now: str) -> str:
    """The app shows local times without a zone; orders compare them with times that have one."""
    when = datetime.fromisoformat(value)
    return value if when.tzinfo else when.replace(tzinfo=datetime.fromisoformat(now).tzinfo).isoformat()


# Shopee's tracking page: "25 Dec" / "Today", then "17:30", then the message, each on its own line.
_DAY_LINE = re.compile(r"^(?:(today|yesterday)|(\d{1,2})\s+([A-Za-z]{3})[a-z]*)$", re.I)
_CLOCK_LINE = re.compile(r"^(\d{1,2}):(\d{2})$")
_ADS = re.compile(r"^(you may also like|recommended for you)$", re.I)
_PICKED_UP = re.compile(r"has picked up", re.I)
_PREPARING = re.compile(r"preparing", re.I)
_PLACED = re.compile(r"order is placed", re.I)


def _event_state(message: str) -> str:
    """Order state named by one Shopee tracking message, '' when none."""
    if _PLACED.search(message):
        return "ordered"
    if _PICKED_UP.search(message):
        return "shipped"
    if pickup_failed(message) or _PREPARING.search(message):
        return "packed"
    if PICKUP.search(message.lower()) and classify(message) not in ("out_for_delivery", "failed_attempt", "delivered", "returned"):
        return "packed"
    return classify(message)


_NOT_THERE_YET = ("to ship", "shipped", "departed from china", "arrived thailand")
_ESTIMATE = re.compile(r"^(?:estimated delivery date|delivered on)\b", re.I)


def _with_page_status(state: str, lines: list[str]) -> str:
    """Shopee's own status line (above "Estimated delivery date") decides about delivery, not the wording of a scan."""
    at = next((i for i, line in enumerate(lines) if _ESTIMATE.match(line)), 0)
    status = lines[at - 1].lower() if at else ""
    if status == "delivered":
        return "delivered"
    if status == "out for delivery":
        return state if state == "failed_attempt" else "out_for_delivery"
    if status == "to ship" and state in ("out_for_delivery", "failed_attempt"):
        return "packed"
    if status in _NOT_THERE_YET and state == "delivered":
        return "in_transit"
    return state


def _shopee_events(lines: list[str], ref: datetime) -> list[dict[str, str]]:
    events: list[dict[str, str]] = []
    for day, clock, message in zip(lines, lines[1:], lines[2:]):
        if _ADS.match(day):
            break
        d, c = _DAY_LINE.match(day), _CLOCK_LINE.match(clock)
        if not d or not c or _DAY_LINE.match(message):
            continue
        if d.group(1):
            date = ref - timedelta(days=1 if d.group(1).lower() == "yesterday" else 0)
            when = date.replace(hour=int(c.group(1)), minute=int(c.group(2)), second=0, microsecond=0, tzinfo=None).isoformat()
        else:
            when = _when(d.group(2), d.group(3), None, c.group(1), c.group(2), ref)
        event = {"time": when, "event": message, "location": ""}
        if when and event not in events:
            events.append(event)
    return events


def parse_tracking_text(text: str, now: str) -> dict[str, Any]:
    """State, tracking number and timeline (newest first) of a shop app's delivery detail page."""
    ref = datetime.fromisoformat(now)
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    shopee = _shopee_events(lines, ref)
    if shopee:
        found = find_tracking_numbers("\n".join(lines[: lines.index(shopee[0]["event"])]))
        state = _with_page_status(next((s for s in (_event_state(e["event"]) for e in shopee) if s), ""), lines)
        return {"state": state, "tracking_number": found[0][0] if found else "", "events": shopee}
    header = ""
    for i, line in enumerate(lines[:-1]):
        if line.lower() in _HEADERS:
            header = classify(lines[i + 1]) or ("in_transit" if lines[i + 1].lower() == "in transit" else "")
            break
    events: list[dict[str, str]] = []
    for i, line in enumerate(lines):
        m = _TIME_LINE.match(line)
        if not m or i == 0:
            continue
        when = _when(*m.groups(), ref)
        prev = lines[i - 1]
        if not when or _TIME_LINE.match(prev):
            continue
        place = _PLACE.search(prev)
        events.append(
            {"time": when, "event": _PLACE.sub("", prev).strip(), "location": place.group(1).strip() if place else ""}
        )
    found = find_tracking_numbers(text)
    state = header
    if events:
        latest = classify(events[0]["event"])
        if latest in ("delivered", "out_for_delivery", "failed_attempt", "returned"):
            state = latest
        elif not state and latest:
            state = latest
    return {"state": state, "tracking_number": found[0][0] if found else "", "events": events}


def _plain_number(value: Any) -> str:
    """An order number the way Kurir keeps it: upper case, without '#'."""
    return str(value or "").strip().lstrip("#").strip().upper()


def _order_number(entry: dict[str, Any]) -> str:
    number = _plain_number(entry.get("order_number"))
    if number:
        return number
    for key in ("detail_text", "tracking_text", "list_entry"):
        m = _ORDER_NO.search(str(entry.get(key) or ""))
        if m:
            return m.group(1).upper()
    return ""


# Card lines that are no product name: prices, quantities, status labels, shop badges.
_NOT_PRODUCT = re.compile(
    r"(?i)฿|\bx\s?\d+\b|\btotal\b|^variation|^(to (pay|ship|receive|review)|completed|cancelled|mall|preferred|"
    r"official store|buy again|contact seller|view details|order received|rate)$"
)


# A Lazada card: "Product: <name> / <image or shop> | <event>".
_LZ_PRODUCT = re.compile(r"^Product: (.+?)(?: / .*)?$")
_LZ_EVENT = re.compile(r"^\d{1,2} [A-Z][a-z]{2}-\d{1,2} [A-Z][a-z]{2}\b")
# Lazada's text for orders the seller delivers without a courier: there are no scans to wait for.
_SELLER_DELIVERS = re.compile(r"seller handles the delivery", re.I)


def card_item(list_entry: str) -> str:
    """The product name on an order card of the app: the longest line that is no price, quantity or label."""
    first = str(list_entry or "").split(" | ")[0].strip()
    m = _LZ_PRODUCT.match(first)
    if m:
        return m.group(1).strip()
    if _LZ_EVENT.match(first) or _SELLER_DELIVERS.search(first):
        return ""
    lines = [p.strip() for p in str(list_entry or "").split("|")]
    names = [p for p in lines if len(p) >= 12 and not _NOT_PRODUCT.search(p)]
    return max(names, key=len) if names else ""


def companion_to_updates(data: dict[str, Any], now: str) -> tuple[list[OrderUpdate], list[dict[str, Any]]]:
    """Order updates (only for entries with an order number) and parcel timelines of one app sync."""
    if not data or data.get("ok") is False:
        return [], []
    shop = str(data.get("shop") or "")
    updates: list[OrderUpdate] = []
    parcels: list[dict[str, Any]] = []
    for entry in data.get("orders") or []:
        parsed = parse_tracking_text(str(entry.get("tracking_text") or entry.get("detail_text") or ""), now)
        tns = [normalize_tracking_number(t) for t in entry.get("tracking_numbers") or [] if t]
        if parsed["tracking_number"] and parsed["tracking_number"] not in tns:
            tns.insert(0, parsed["tracking_number"])
        state = "cancelled" if entry.get("cancelled") else parsed["state"]
        when = _with_zone(parsed["events"][0]["time"], now) if parsed["events"] else now
        number = _order_number(entry)
        if number:
            if not state:
                state = classify(str(entry.get("list_status") or ""))
            # A card from the "To Ship" list is a paid order the seller has not handed over yet.
            if not state and str(entry.get("list_tab") or "").lower() == "to ship":
                state = "ordered"
            if not state and _SELLER_DELIVERS.search(str(entry.get("detail_text") or "")):
                state = "shipped"
            name = card_item(str(entry.get("list_entry") or ""))
            updates.append(
                OrderUpdate(
                    shop=shop,
                    order_numbers=[number],
                    state=state,
                    source="companion",
                    time=when,
                    tracking_numbers=tns,
                    items=[OrderItem(name=name)] if name else [],
                )
            )
        status = ORDER_TO_PARCEL.get(state, "")
        for tn in [t for t in tns if not is_reference(t)][:1]:
            if parsed["events"] or status:
                parcels.append({"tracking_number": tn, "status": status, "events": parsed["events"], "shop": shop})
    for closed in data.get("closed_items") or []:
        number = _plain_number(closed.get("order_number"))
        if number:
            updates.append(
                OrderUpdate(shop=shop, order_numbers=[number], state=str(closed.get("state") or "cancelled").lower(), source="companion", time=now)
            )
    return updates, parcels


def push_to_update(shop: str, title: str, text: str, known: dict[str, str], now: str) -> OrderUpdate | None:
    """A shop push counts only when it names an order or tracking number Kurir already knows, plus a state."""
    blob = f"{title}\n{text}"
    state = classify(blob)
    if not state:
        return None
    for raw in _NUMBER.findall(blob.upper()):
        kind = known.get(raw) or known.get(normalize_tracking_number(raw))
        if kind == "order":
            return OrderUpdate(shop=shop, order_numbers=[raw], state=state, source="push", time=now)
        if kind == "tracking" and state in _PARCEL_NEWS:
            return OrderUpdate(shop=shop, state=state, source="push", time=now, tracking_numbers=[normalize_tracking_number(raw)])
    return None


def open_items(book: OrderBook, shop: str) -> list[str]:
    """Open orders of a shop for the app: '<first item> #ON:<order number> #TN:<tracking number>'."""
    out: list[str] = []
    for order in book.orders.values():
        if order.shop != shop or order.state in ORDER_FINAL:
            continue
        names = [i.name for i in order.items if not i.cancelled]
        entry = f"{names[0] if names else order.order_number} #ON:{order.order_number}"
        if order.parcels:
            entry += f" #TN:{order.parcels[0]}"
        out.append(entry)
    return out


# Hours (local time) in which the app may be asked to sync; no syncs at night, the app wakes the tablet.
SYNC_HOURS_ALL = range(7, 19)
# Hours in which the app reads every card of the order list, so that new orders show up even when
# no shop mail arrives (Shopee sends none for most orders).
DISCOVER_HOURS = (8, 10, 13, 16, 18)


def sync_command(shop: str, items: list[str], discover: bool, stamp: str) -> dict[str, Any] | None:
    """The command for the app, or None when there is nothing to ask for.

    The open orders are always sent, so the app can stop once it has seen them all. With discovery it also
    reads the lists of orders that are not handed over yet, which is how new Shopee orders are found.
    """
    if not items and not discover:
        return None
    cmd: dict[str, Any] = {"command": f"sync_{shop}", "request_id": f"kurir-{shop}-{stamp}"}
    if discover:
        cmd["details"] = True
        if items:
            # Not "open_items": app versions before 0.6.6 would then skip the search for new orders.
            cmd["known_items"] = items
    else:
        cmd["open_items"] = items
    return cmd


def push_sync(update: OrderUpdate | None, text: str, hour: int) -> tuple[bool, bool]:
    """Whether a shop push should start a sync, and whether a full one.

    Ads and coupons start nothing, and nothing at night: the app wakes the tablet for every sync.
    A push about a known order or parcel starts a short sync; a push that names an order state or an
    order number Kurir does not know yet starts a full sync, which finds new orders.
    """
    if hour not in SYNC_HOURS_ALL:
        return False, False
    if update is not None:
        return True, False
    numbers = [n for n in _NUMBER.findall((text or "").upper()) if any(c.isdigit() for c in n)]
    if classify(text) or numbers:
        return True, True
    return False, False


# So long without an answer, a command counts as lost: the tablet slept and its connection was gone.
ANSWER_WAIT = timedelta(minutes=3)
SILENT_HOURS_FOR_ALERT = 3


class PendingSyncs:
    """Commands the app has not answered yet, by shop. The app answers every one, also when it skips the sync."""

    def __init__(self) -> None:
        self._open: dict[str, bool] = {}
        self._silent: dict[str, int] = {}

    def wants_discovery(self, shop: str) -> bool:
        """True while a search for new orders has not been answered."""
        return self._open.get(shop, False)

    def sent(self, shop: str, discover: bool) -> None:
        self._open[shop] = discover or self.wants_discovery(shop)

    def answered(self, shop: str) -> None:
        self._open.pop(shop, None)
        self._silent.pop(shop, None)

    def retry(self, shop: str, hour: int, app_busy: bool) -> bool | None:
        """Whether to search for new orders in the next try; None when nothing has to be sent again."""
        if shop not in self._open:
            return None
        if app_busy:
            # It works on a command or waits for the tablet: commands do arrive.
            self.answered(shop)
            return None
        return self._open[shop] if hour in SYNC_HOURS_ALL else None

    def hour_without_answer(self, shop: str, hour: int) -> bool:
        """Call before the next hourly command. True exactly when the app has been silent for too long."""
        if hour == SYNC_HOURS_ALL.start:
            # Nothing was asked in the night: the count starts again.
            self._silent.pop(shop, None)
            return False
        if shop not in self._open:
            return False
        self._silent[shop] = self._silent.get(shop, 0) + 1
        return self._silent[shop] == SILENT_HOURS_FOR_ALERT
