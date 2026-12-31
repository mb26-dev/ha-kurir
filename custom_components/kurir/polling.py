"""Which parcels are asked how often. Pure Python, no Home Assistant imports."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any

from .const import (
    CARRIER_CAINIAO,
    CARRIER_FLASH,
    CARRIER_SPX,
    ORDER_FAILED_ATTEMPT,
    ORDER_FINAL,
    ORDER_OUT_FOR_DELIVERY,
    STATUS_DELIVERED,
    STATUS_FAILED_ATTEMPT,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_RETURNED,
)
from .orders import Order

# Parcels that are with the driver or about to be are asked this often (free, no quota).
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


# Scans after which a Shopee Express parcel goes out within hours; the last one is the Shopee app's wording.
_NEAR = ("Arrived at local hub", "Driver assigned", "Parcel has arrived at the last mile branch")


def fast_spx(parcels: dict[str, dict[str, Any]], hour: int) -> list[str]:
    """Shopee Express parcels at the local hub or with the driver."""
    if hour not in FAST_POLL_HOURS:
        return []
    out: list[str] = []
    for tn, parcel in parcels.items():
        track = parcel.get("track") or {}
        if parcel.get("carrier") != CARRIER_SPX:
            continue
        near = track.get("status") == STATUS_IN_TRANSIT and str(track.get("event") or "").startswith(_NEAR)
        if near or track.get("status") in (STATUS_OUT_FOR_DELIVERY, STATUS_FAILED_ATTEMPT):
            out.append(tn)
    return out


def maybe_spx(parcels: dict[str, dict[str, Any]]) -> list[str]:
    """Parcels stored as Flash Express that Shopee Express may carry: inside Thailand both use "TH..." numbers.

    The number does not tell which of the two it is, only Shopee Express itself does. A delivered parcel is asked once.
    """
    out: list[str] = []
    for tn, parcel in parcels.items():
        if parcel.get("carrier") != CARRIER_FLASH or not tn.startswith("TH") or parcel.get("shop") not in ("shopee", "", None):
            continue
        if (parcel.get("track") or {}).get("status") == STATUS_DELIVERED and parcel.get("spx_checked"):
            continue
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


def closed_parcels(parcels: dict[str, dict[str, Any]], orders: Iterable[Order]) -> set[str]:
    """Parcels without news to expect: on their way back, or all their orders are closed. No paid request for them."""
    linked: dict[str, bool] = {}
    for order in orders:
        for tn in order.parcels:
            linked[tn] = linked.get(tn, True) and order.state in ORDER_FINAL
    return {tn for tn, p in parcels.items() if (p.get("track") or {}).get("status") == STATUS_RETURNED or linked.get(tn, False)}
