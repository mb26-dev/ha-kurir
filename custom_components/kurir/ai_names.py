"""Optional short English item names through an AI task entity.

The AI only names items. Order numbers, tracking numbers and states always come from the
parsers; anything the AI returns that does not fit is ignored.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import re
from typing import Any, Iterable

from .orders import Order, OrderItem, OrderUpdate

_LOGGER = logging.getLogger(__name__)

MAX_TEXT = 4000
MAX_NAME = 80
_NUMBER = re.compile(r"\d{8,}|[A-Z]{2}\d{6,}")


def _non_latin(name: str) -> bool:
    return any(ch.isalpha() and ord(ch) > 0x24F for ch in name)


def readable_names(items: list[OrderItem]) -> bool:
    """True when there are items and all their names are in Latin script."""
    return bool(items) and not any(_non_latin(item.name) for item in items)


def needs_ai(update: OrderUpdate) -> bool:
    """Only for updates with an order number whose items are missing or not in Latin script."""
    return bool(update.order_numbers) and not readable_names(update.items)


def naming_requests(orders: Iterable[Order]) -> list[OrderUpdate]:
    """One name-only request per stored order that still has items in a non-Latin script.

    Covers names that came in without the AI (import, companion app). The requests carry no
    state and no source; apply the AI answer with OrderBook.rename_items.
    """
    out: list[OrderUpdate] = []
    for order in orders:
        items = [OrderItem(name=i.name, name_original=i.name_original or i.name) for i in order.items if _non_latin(i.name)]
        if items:
            out.append(OrderUpdate(shop=order.shop, order_numbers=[order.order_number], items=items))
    return out


def build_prompt(items: list[OrderItem], text: str) -> str:
    lines = [
        "You name products from an online shop order for a short list in a smart home app.",
        'Answer only with JSON: {"items": ["name", ...]}.',
        "Each name: English, at most 6 words, what the product is (no shop, price, order or tracking numbers).",
    ]
    if items:
        lines.append(f"Give exactly {len(items)} names, in this order, for these products:")
        lines += [f"- {item.name_original or item.name}" for item in items]
    else:
        lines.append("List the ordered products found in this shop mail:")
        lines.append(text[:MAX_TEXT])
    return "\n".join(lines)


def _names(result: Any) -> list[str] | None:
    if isinstance(result, str):
        try:
            result = json.loads(result)
        except ValueError:
            return None
    if isinstance(result, dict):
        result = result.get("items")
    if not isinstance(result, list) or not result:
        return None
    names: list[str] = []
    for value in result:
        if not isinstance(value, str):
            return None
        name = " ".join(value.split())
        if not name or len(name) > MAX_NAME or _NUMBER.search(name):
            return None
        names.append(name)
    return names


def apply_ai_result(update: OrderUpdate, result: Any) -> OrderUpdate:
    """A copy of the update with AI names, or the update unchanged when the answer does not fit."""
    names = _names(result)
    if names is None:
        return update
    if update.items:
        if len(names) != len(update.items):
            return update
        items = [dataclasses.replace(item, name=name, name_original=item.name_original or item.name) for item, name in zip(update.items, names)]
    else:
        items = [OrderItem(name=name, name_original="") for name in names]
    return dataclasses.replace(update, items=items)


async def async_translate(hass: Any, entity_id: str, update: OrderUpdate, text: str) -> OrderUpdate:
    """Ask the AI task entity; any failure leaves the update as it was."""
    try:
        response = await hass.services.async_call(
            "ai_task",
            "generate_data",
            {"task_name": "Kurir item names", "entity_id": entity_id, "instructions": build_prompt(update.items, text)},
            blocking=True,
            return_response=True,
        )
    except Exception as err:  # noqa: BLE001 - AI is optional, the order still counts without it
        _LOGGER.debug("AI item names failed: %s", err)
        return update
    data = (response or {}).get("data") if isinstance(response, dict) else None
    return apply_ai_result(update, data)
