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
