"""Which parcels are asked how often. Pure Python, no Home Assistant imports."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from .const import (
    CARRIER_CAINIAO,
    ORDER_FAILED_ATTEMPT,
    ORDER_OUT_FOR_DELIVERY,
    STATUS_DELIVERED,
    STATUS_FAILED_ATTEMPT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_RETURNED,
)
from .orders import Order

# AliExpress parcels that are with the driver are asked this often (free, no quota).
FAST_POLL = timedelta(minutes=10)
FAST_POLL_HOURS = range(7, 22)

# While the Kurir Companion app read a parcel's order this recently, the paid eTrackings fallback
# is not asked. Longer than the night, when the app does not sync.
APP_FRESH = timedelta(hours=20)


def fast_cainiao(parcels: dict[str, dict[str, Any]], orders: Iterable[Order], hour: int) -> list[str]:
    """AliExpress parcels out for delivery, according to the courier or to the shop's mail."""
    if hour not in FAST_POLL_HOURS:
        return []
    due = {
        tn for order in orders if order.state in (ORDER_OUT_FOR_DELIVERY, ORDER_FAILED_ATTEMPT) for tn in order.parcels
    }
    out: list[str] = []
    for tn, parcel in parcels.items():
        status = (parcel.get("track") or {}).get("status")
        if parcel.get("carrier") != CARRIER_CAINIAO or status in (STATUS_DELIVERED, STATUS_RETURNED):
            continue
        if tn in due or status in (STATUS_OUT_FOR_DELIVERY, STATUS_FAILED_ATTEMPT):
            out.append(tn)
    return out


def covered_by_app(parcel: dict[str, Any], now: datetime) -> bool:
    """True while the app has read this parcel (or the order it belongs to) recently."""
    for key in ("app_seen", "imported_last"):
        try:
            seen = datetime.fromisoformat(parcel.get(key) or "")
        except ValueError:
            continue
        if seen.tzinfo is not None and now - seen < APP_FRESH:
            return True
    return False
