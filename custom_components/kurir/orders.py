"""Orders: state model and order book. Pure Python, no Home Assistant imports."""

from __future__ import annotations

from .const import (
    ORDER_CANCELLED,
    ORDER_DELIVERED,
    ORDER_FAILED_ATTEMPT,
    ORDER_FINAL,
    ORDER_IN_TRANSIT,
    ORDER_ORDERED,
    ORDER_OUT_FOR_DELIVERY,
    ORDER_PACKED,
    ORDER_RANK,
    ORDER_RETURNED,
    STATUS_DELIVERED,
    STATUS_FAILED_ATTEMPT,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_PACKED,
    STATUS_PENDING,
    STATUS_RETURNED,
)

# Parcel status (courier view) -> order state
PARCEL_TO_ORDER = {
    STATUS_PENDING: ORDER_ORDERED,
    STATUS_PACKED: ORDER_PACKED,
    STATUS_IN_TRANSIT: ORDER_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY: ORDER_OUT_FOR_DELIVERY,
    STATUS_FAILED_ATTEMPT: ORDER_FAILED_ATTEMPT,
    STATUS_DELIVERED: ORDER_DELIVERED,
    STATUS_RETURNED: ORDER_RETURNED,
}


def next_state(current: str, proposed: str, *, shop_source: bool) -> str:
    """State after a source reports `proposed`.

    Forward only; delivered can only become returned; cancelled/returned are final and
    only shop sources (mail, shop app) may set them.
    """
    if not proposed or proposed == current:
        return current
    if proposed in (ORDER_CANCELLED, ORDER_RETURNED):
        if not shop_source or current in (ORDER_CANCELLED, ORDER_RETURNED):
            return current
        if proposed == ORDER_CANCELLED and current == ORDER_DELIVERED:
            return current
        return proposed
    if current in ORDER_FINAL:
        return current
    if proposed not in ORDER_RANK:
        return current
    cur_rank = ORDER_RANK.get(current, 0)
    new_rank = ORDER_RANK[proposed]
    if new_rank > cur_rank or (new_rank == cur_rank and {current, proposed} == {ORDER_OUT_FOR_DELIVERY, ORDER_FAILED_ATTEMPT}):
        return proposed
    return current


def state_from_parcels(parcel_states: list[str]) -> str | None:
    """Order state from its parcels: the least advanced parcel decides."""
    states = [PARCEL_TO_ORDER[s] for s in parcel_states if s in PARCEL_TO_ORDER]
    if not states:
        return None
    if all(s == ORDER_RETURNED for s in states):
        return ORDER_RETURNED
    ranked = [s for s in states if s in ORDER_RANK]
    if not ranked:
        return None
    return min(ranked, key=lambda s: ORDER_RANK[s])


# --------------------------------------------------------------------------
# Order book
# --------------------------------------------------------------------------

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

from .carriers import is_reference, normalize_tracking_number
from .const import ORDER_SHOPS, ORDER_STATES, STUCK_DAYS

# Sources that speak for the shop (may cancel / return an order)
SHOP_SOURCES = frozenset({"mail", "companion", "push", "import"})
MAX_EVENTS = 30


@dataclass
class OrderItem:
    """One product line of an order."""

    name: str
    name_original: str = ""
    variant: str = ""
    qty: int = 1
    cancelled: bool = False


@dataclass
class Order:
    """One shop order, identified by shop + order number."""

    shop: str
    order_number: str
    placed_at: str = ""
    state: str = ORDER_ORDERED
    state_since: str = ""
    state_source: str = ""
    items: list[OrderItem] = field(default_factory=list)
    parcels: list[str] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    closed_at: str = ""
    last_activity: str = ""

    @property
    def key(self) -> str:
        return order_key(self.shop, self.order_number)

    def as_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Order:
        data = dict(data)
        data["items"] = [OrderItem(**i) for i in data.get("items", [])]
        known = set(cls.__dataclass_fields__)
        return cls(**{k: v for k, v in data.items() if k in known})


@dataclass
class OrderUpdate:
    """What one source says about one or more orders."""

    shop: str
    order_numbers: list[str] = field(default_factory=list)
    state: str = ""
    source: str = ""
    time: str = ""
    items: list[OrderItem] = field(default_factory=list)
    tracking_numbers: list[str] = field(default_factory=list)
    placed_at: str = ""
    cancelled_items: list[str] = field(default_factory=list)


def _item_names(item: OrderItem) -> set[str]:
    return {n.casefold() for n in (item.name, item.name_original) if n}


def _same_item(items: list[OrderItem], new: OrderItem) -> OrderItem | None:
    """The known item with the same name or original name."""
    wanted = _item_names(new)
    return next((item for item in items if _item_names(item) & wanted), None)


def order_key(shop: str, order_number: str) -> str:
    return f"{shop}:{order_number}"


def _parse(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None


# Scans that show where a parcel is, unlike "delivery details updated" or a message of the driver.
# "Handed to domestic courier" is missing on purpose: that news from abroad comes late.
_MOVING = re.compile(r"hub|warehouse|facility|sort|departed|arrived|handed to courier by seller|picked up", re.I)


def _latest(a: str, b: str) -> str:
    """The later of two ISO times, whatever their zones are."""
    first, second = _parse(a), _parse(b)
    if first is None or second is None:
        return b if first is None else a
    if first.tzinfo is None:
        first = first.replace(tzinfo=second.tzinfo)
    elif second.tzinfo is None:
        second = second.replace(tzinfo=first.tzinfo)
    return a if first >= second else b


def _is_later(a: str, b: str, now: str) -> bool:
    """a is at least a minute after b. A time without a zone counts as local (the zone of now)."""
    first, second = _age(a, now), _age(b, now)
    return first is not None and second is not None and second - first >= timedelta(minutes=1)


def _age(value: str, now: str) -> timedelta | None:
    """Time from value to now. A time without a zone counts as local (the zone of now)."""
    then, cur = _parse(value), _parse(now)
    if then is None or cur is None:
        return None
    if then.tzinfo is None:
        then = then.replace(tzinfo=cur.tzinfo)
    elif cur.tzinfo is None:
        cur = cur.replace(tzinfo=then.tzinfo)
    return cur - then


class OrderBook:
    """All orders of one Kurir entry plus the last known status of their parcels."""

    def __init__(self) -> None:
        self.orders: dict[str, Order] = {}
        self.parcel_states: dict[str, str] = {}
        # Parcels a shop has named as delivered while other parcels of the order are still on their way.
        self._arrived: dict[str, str] = {}

    # ------------------------------------------------------------- updates

    def apply(self, update: OrderUpdate, now: str) -> list[tuple[Order, str]]:
        """Apply a source update. Returns (order, previous_state) for new orders and state changes."""
        changed: list[tuple[Order, str]] = []
        when = update.time or now
        numbers = [n.strip() for n in update.order_numbers if n and n.strip()]
        if not numbers and update.tracking_numbers:
            # A mail that names only the package (AliExpress: "Package 8649... is out for delivery")
            # moves the known orders of that parcel; it never creates an order.
            tns = {normalize_tracking_number(t) for t in update.tracking_numbers}
            numbers = [o.order_number for o in self.orders.values() if o.shop == update.shop and tns & set(o.parcels)]
        for number in dict.fromkeys(numbers):
            key = order_key(update.shop, number)
            order = self.orders.get(key)
            created = order is None
            if created:
                order = Order(shop=update.shop, order_number=number, state_since=when, last_activity=when)
                self.orders[key] = order
            previous = "" if created else order.state
            self._merge(order, update, when)
            proposed = update.state
            if order.items and all(i.cancelled for i in order.items):
                proposed = ORDER_CANCELLED
            if proposed == ORDER_DELIVERED and self._others_on_the_way(order, update.tracking_numbers):
                for raw in update.tracking_numbers:
                    if not is_reference(raw):
                        tn = normalize_tracking_number(raw)
                        self.parcel_states[tn], self._arrived[tn] = STATUS_DELIVERED, when
                proposed = ""
            if proposed:
                self._set_state(order, proposed, update.source in SHOP_SOURCES, update.source, when)
            self._derive_from_parcels(order, when)
            if created or order.state != previous:
                changed.append((order, previous))
        return changed

    def rename_items(self, update: OrderUpdate) -> bool:
        """Put AI names on known items; nothing else changes. True when a name changed."""
        changed = False
        for number in update.order_numbers:
            order = self.orders.get(order_key(update.shop, number))
            if order is None:
                continue
            for new in update.items:
                if not new.name or not new.name_original or new.name == new.name_original:
                    continue
                known = _same_item(order.items, new)
                if known is not None and known.name != new.name:
                    known.name, known.name_original = new.name, new.name_original
                    changed = True
        return changed

    def remove(self, shop: str, order_number: str) -> bool:
        """Forget an order (a wrong one, e.g. a checkout number that is no order). True when it existed."""
        return self.orders.pop(order_key(shop, order_number.strip()), None) is not None

    def apply_parcel_state(self, tracking_number: str, parcel_state: str, now: str) -> list[tuple[Order, str]]:
        """A parcel changed status (courier, eTrackings, app timeline)."""
        tn = normalize_tracking_number(tracking_number)
        self.parcel_states[tn] = parcel_state
        changed: list[tuple[Order, str]] = []
        for order in self.orders.values():
            if tn not in order.parcels:
                continue
            previous = order.state
            order.last_activity = now
            self._derive_from_parcels(order, now)
            if order.state != previous:
                changed.append((order, previous))
        return changed

    # ------------------------------------------------------------- queries

    def delivered_parcels(self) -> dict[str, str]:
        """Parcels whose orders have all been delivered, with the time the last one was."""
        done: dict[str, str] = {}
        waiting: set[str] = set()
        for order in self.orders.values():
            for tn in order.parcels:
                if order.state == ORDER_DELIVERED:
                    done[tn] = _latest(done.get(tn, ""), order.state_since)
                else:
                    waiting.add(tn)
        closed = {tn: when for tn, when in done.items() if tn not in waiting and self.parcel_states.get(tn) != STATUS_RETURNED}
        return {**closed, **self._arrived}

    def open_tracking_numbers(self) -> list[str]:
        out: list[str] = []
        for order in self.orders.values():
            if order.state in ORDER_FINAL:
                continue
            for tn in order.parcels:
                if tn not in out:
                    out.append(tn)
        return out

    def stuck(self, order: Order, now: str, days: dict | None = None) -> bool:
        """No news for longer than the shop's limit (never for closed orders)."""
        if order.state in ORDER_FINAL:
            return False
        age = _age(order.last_activity or order.state_since, now)
        if age is None:
            return False
        limit = (days or STUCK_DAYS).get(order.shop, 7)
        return age > timedelta(days=limit)

    # ------------------------------------------------------------- storage

    def as_dict(self) -> dict:
        return {
            "orders": {k: o.as_dict() for k, o in self.orders.items()},
            "parcel_states": dict(self.parcel_states),
        }

    def merge_parcel(self, second: str, tn: str, now: str) -> list[tuple[Order, str]]:
        """Two numbers turned out to be one parcel: keep tn. Returns the orders whose state changed."""
        state = self.parcel_states.pop(second, "")
        if second in self._arrived:
            self._arrived[tn] = self._arrived.pop(second)
        if state == STATUS_DELIVERED:
            self.parcel_states[tn] = state
        changed: list[tuple[Order, str]] = []
        for order in self.orders.values():
            if second not in order.parcels:
                continue
            order.parcels = list(dict.fromkeys(tn if p == second else p for p in order.parcels))
            previous = order.state
            self._derive_from_parcels(order, now)
            if order.state != previous:
                changed.append((order, previous))
        return changed

    def prune(self, now: str, days: int, tracked: set[str]) -> int:
        """Forget orders closed more than days ago, and the status of parcels nobody needs. Returns the number of orders."""
        old = [
            key for key, order in self.orders.items()
            if order.state in ORDER_FINAL
            and (age := _age(order.closed_at or order.state_since, now)) is not None and age > timedelta(days=days)
        ]
        for key in old:
            del self.orders[key]
        needed = tracked.union(*(order.parcels for order in self.orders.values()))
        self.parcel_states = {tn: state for tn, state in self.parcel_states.items() if tn in needed}
        return len(old)

    @classmethod
    def from_dict(cls, data: dict | None) -> OrderBook:
        book = cls()
        for key, raw in ((data or {}).get("orders") or {}).items():
            book.orders[key] = Order.from_dict(raw)
        book.parcel_states = dict((data or {}).get("parcel_states") or {})
        return book

    # ------------------------------------------------------------- internals

    def _merge(self, order: Order, update: OrderUpdate, when: str) -> None:
        if update.placed_at and not order.placed_at:
            order.placed_at = update.placed_at
        if update.items and update.source in SHOP_SOURCES - {"import"} and order.sources == ["import"]:
            # Names typed into another tracker give way to the shop's own item list.
            order.items = []
        # The app only shows a shortened card: its name counts while the order has no items yet.
        items = [] if update.source == "companion" and order.items else update.items
        for item in items:
            if not item.name:
                continue
            known = _same_item(order.items, item)
            if known is None:
                order.items.append(OrderItem(**asdict(item)))
            elif item.name_original and item.name != item.name_original:
                # A translated name for an item we know by its original name.
                known.name, known.name_original = item.name, item.name_original
        for name in update.cancelled_items:
            for item in order.items:
                if name.casefold() in _item_names(item):
                    item.cancelled = True
        for raw in update.tracking_numbers:
            tn = normalize_tracking_number(raw)
            if tn and tn not in order.parcels:
                order.parcels.append(tn)
        if update.source and update.source not in order.sources:
            order.sources.append(update.source)
        order.last_activity = _latest(order.last_activity, when)

    def _set_state(self, order: Order, proposed: str, shop_source: bool, source: str, when: str) -> None:
        if proposed not in ORDER_STATES:
            return
        new = next_state(order.state, proposed, shop_source=shop_source)
        if new == order.state:
            if proposed == new and shop_source and order.state_source == "courier":
                order.state_source = source  # the shop says so, too: its word counts from now on
            return
        order.state = new
        order.state_since = when
        order.state_source = source
        order.events.append({"time": when, "state": new, "source": source})
        del order.events[:-MAX_EVENTS]
        if new in ORDER_FINAL and not order.closed_at:
            order.closed_at = when

    def _others_on_the_way(self, order: Order, named: list[str]) -> bool:
        """A source names some parcels of the order as delivered: is another one still to come?"""
        arrived = {normalize_tracking_number(tn) for tn in named if not is_reference(tn)} - {""}
        if not arrived:
            return False
        done = {STATUS_DELIVERED, STATUS_RETURNED}
        if order.shop != "aliexpress":
            # A number nobody has seen a scan of may be an old one; then the word of the shop counts.
            done.add("")
        rest = [tn for tn in order.parcels if tn not in arrived and not is_reference(tn)]
        return any(self.parcel_states.get(tn, "") not in done for tn in rest)

    def recheck(self, scans: dict[str, tuple[str, str]], now: str, failed: set[str] = frozenset()) -> list[tuple[Order, str]]:
        """Orders whose parcel is back at a hub, or never was out for delivery.

        scans: time and name of the newest event of each parcel. Everywhere else states only go forward,
        because sources lag behind each other. Here the time of the scan proves that it is the later news.
        What a shop said stays: only a state that came from the courier is taken back.
        failed: parcels with a real failed attempt in their timeline; that stays until the next try.
        """
        changed: list[tuple[Order, str]] = []
        for order in self.orders.values():
            if order.state not in (ORDER_OUT_FOR_DELIVERY, ORDER_FAILED_ATTEMPT) or order.state_source != "courier":
                continue
            states = [self.parcel_states.get(tn) for tn in order.parcels]
            if STATUS_OUT_FOR_DELIVERY in states or STATUS_FAILED_ATTEMPT in states:
                continue
            if order.state == ORDER_FAILED_ATTEMPT and failed.intersection(order.parcels):
                continue
            for tn, state in zip(order.parcels, states):
                when, event = scans.get(tn, ("", ""))
                if state == STATUS_IN_TRANSIT and _MOVING.search(event) and _is_later(when, order.state_since, now):
                    changed.append((order, order.state))
                    order.state, order.state_since = ORDER_IN_TRANSIT, now
                    order.events.append({"time": now, "state": ORDER_IN_TRANSIT, "source": "courier"})
                    del order.events[:-MAX_EVENTS]
                    break
        return changed

    def _derive_from_parcels(self, order: Order, when: str) -> None:
        if not order.parcels or order.state in ORDER_FINAL:
            return
        if all(tn not in self.parcel_states for tn in order.parcels):
            return
        known = [self.parcel_states.get(tn, STATUS_PENDING) for tn in order.parcels if not is_reference(tn) or tn in self.parcel_states]
        derived = state_from_parcels(known)
        if derived:
            self._set_state(order, derived, False, "courier", when)


STORE_DATA_VERSION = 2


def migrate_store(data: dict | None) -> dict:
    """Bring stored Kurir data to the current layout (0.x had parcels only)."""
    data = dict(data or {})
    data.setdefault("parcels", {})
    data.setdefault("etrackings_usage", {"month": "", "count": 0})
    if not isinstance(data.get("order_book"), dict):
        data["order_book"] = {"orders": {}, "parcel_states": {}}
    _clean_card_names(data)
    _undo_false_delivery(data)
    data["version"] = STORE_DATA_VERSION
    return data


def _undo_false_delivery(data: dict) -> None:
    """1.0.0b15 read "in the process of being delivered" as delivered: put those parcels and orders back."""
    book = data["order_book"]
    for tn, parcel in data["parcels"].items():
        track = parcel.get("track") or {}
        events = track.get("events") or []
        latest = str(events[0].get("event") or "") if events else ""
        if track.get("status") != STATUS_DELIVERED or "being delivered" not in latest.lower():
            continue
        track["status"], track["delivered_at"] = STATUS_OUT_FOR_DELIVERY, ""
        if tn in (book.get("parcel_states") or {}):
            book["parcel_states"][tn] = STATUS_OUT_FOR_DELIVERY
        for order in (book.get("orders") or {}).values():
            if tn in (order.get("parcels") or []) and order.get("state") == ORDER_DELIVERED:
                order["state"], order["closed_at"] = ORDER_OUT_FOR_DELIVERY, ""


_CARD_PRODUCT = re.compile(r"^Product: (.+?)(?: / .*)?$")
_CARD_EVENT = re.compile(r"^\d{1,2} [A-Z][a-z]{2}-\d{1,2} [A-Z][a-z]{2}\b")


def _clean_card_names(data: dict) -> None:
    """Remove raw Lazada card texts that 1.0.0b13 stored as item and parcel names."""

    def raw(item: dict) -> bool:
        return any(rx.match(str(item.get(k) or "")) for rx in (_CARD_PRODUCT, _CARD_EVENT) for k in ("name", "name_original"))

    first: dict[str, str] = {}
    for order in (data["order_book"].get("orders") or {}).values():
        items = order.get("items") or []
        clean = [i for i in items if not raw(i)]
        if not clean:
            for item in items:
                m = _CARD_PRODUCT.match(str(item.get("name_original") or item.get("name") or ""))
                if m:
                    clean = [{**item, "name": m.group(1), "name_original": ""}]
                    break
        order["items"] = clean
        if clean:
            for tn in order.get("parcels") or []:
                first.setdefault(tn, clean[0]["name"])
    for tn, parcel in data["parcels"].items():
        name = str(parcel.get("name") or "")
        m = _CARD_PRODUCT.match(name)
        if m or _CARD_EVENT.match(name):
            parcel["name"] = first.get(tn) or (m.group(1) if m else tn)


_URGENCY = {"failed_attempt": 0, "out_for_delivery": 1, "in_transit": 2, "shipped": 3, "packed": 4, "ordered": 5}


def order_rows(book: OrderBook, tracks: dict, now: str, keep_days: int, stuck_days: dict | None) -> list[dict]:
    """Orders for the sensor and the card: open ones and those closed within keep_days (0 = all)."""
    rows: list[dict] = []
    for order in book.orders.values():
        if order.state in ORDER_FINAL and keep_days > 0:
            age = _age(order.closed_at or order.state_since, now)
            if age is not None and age > timedelta(days=keep_days):
                continue
        parcels = []
        for tn in order.parcels:
            track = tracks.get(tn) or {}
            parcels.append(
                {
                    "tracking_number": tn,
                    "status": track.get("status") or book.parcel_states.get(tn, ""),
                    "event": track.get("event", ""),
                    "time": track.get("time", ""),
                    "events": list(track.get("events") or [])[:8],
                }
            )
        rows.append(
            {
                "shop": order.shop,
                "order_number": order.order_number,
                "state": order.state,
                "state_since": order.state_since,
                "stuck": book.stuck(order, now, stuck_days),
                "items": [i.name for i in order.items if not i.cancelled],
                "parcels": parcels,
                "placed_at": order.placed_at,
                "closed_at": order.closed_at,
                "source": order.state_source,
            }
        )

    def newest(row: dict) -> float:
        when = _parse(row["state_since"])
        return -when.timestamp() if when else 0.0

    rows.sort(key=lambda r: (r["state"] in ORDER_FINAL, _URGENCY.get(r["state"], 9), newest(r)))
    return rows


def updates_from_import(data: dict, now: str) -> list[OrderUpdate]:
    """Orders from another tracker (kurir.import_orders). Entries without a shop of Kurir or an order number are skipped."""
    out: list[OrderUpdate] = []
    for raw in (data or {}).get("orders") or []:
        shop = str(raw.get("shop") or "").lower()
        number = str(raw.get("order_number") or "").strip()
        if shop not in ORDER_SHOPS or not number:
            continue
        state = str(raw.get("state") or "")
        out.append(
            OrderUpdate(
                shop=shop,
                order_numbers=[number],
                state=state if state in ORDER_STATES else "",
                source="import",
                time=now,
                items=[OrderItem(name=str(n), name_original=str(n)) for n in raw.get("items") or [] if str(n).strip()],
                tracking_numbers=[normalize_tracking_number(t) for t in raw.get("tracking_numbers") or [] if t],
                placed_at=str(raw.get("placed_at") or ""),
            )
        )
    return out
