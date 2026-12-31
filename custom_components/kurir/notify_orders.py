"""Messages about orders to the notify services picked in the options.

The texts and build_message are pure Python; async_setup is the Home Assistant glue.
"""

from __future__ import annotations

from collections.abc import Iterable
import logging
from typing import Any

from .const import CONF_NOTIFY_EVENTS, CONF_NOTIFY_TARGETS, DEFAULT_NOTIFY_EVENTS, EVENT_ORDER_UPDATE

_LOGGER = logging.getLogger(__name__)

EVENT_SOURCE_FAILED = "kurir_source_failed"
EVENT_ORDER_STUCK = "kurir_order_stuck"
SHOP_LABELS = {"lazada": "Lazada", "shopee": "Shopee", "aliexpress": "AliExpress"}
ORDER_STATE_EVENTS = ("out_for_delivery", "failed_attempt", "delivered", "cancelled")

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "out_for_delivery": "Out for delivery today",
        "failed_attempt": "The courier could not deliver it",
        "delivered": "Delivered",
        "cancelled": "Cancelled",
        "stuck": "No news for {days} days",
        "order": "Order {number}",
        "source_failed_title": "Kurir: order updates stopped",
        "source_failed": "{source} does not work any more: {error}",
    },
    "de": {
        "out_for_delivery": "Heute in Zustellung",
        "failed_attempt": "Der Kurier konnte nicht zustellen",
        "delivered": "Zugestellt",
        "cancelled": "Storniert",
        "stuck": "Seit {days} Tagen keine Neuigkeit",
        "order": "Bestellung {number}",
        "source_failed_title": "Kurir: keine Bestell-Updates mehr",
        "source_failed": "{source} funktioniert nicht mehr: {error}",
    },
    "th": {
        "out_for_delivery": "กำลังนำส่งวันนี้",
        "failed_attempt": "พนักงานนำส่งไม่สำเร็จ",
        "delivered": "ส่งถึงแล้ว",
        "cancelled": "ยกเลิกแล้ว",
        "stuck": "ไม่มีความคืบหน้ามา {days} วัน",
        "order": "คำสั่งซื้อ {number}",
        "source_failed_title": "Kurir: หยุดรับการอัปเดตคำสั่งซื้อ",
        "source_failed": "{source} ใช้งานไม่ได้แล้ว: {error}",
    },
    "id": {
        "out_for_delivery": "Sedang diantar hari ini",
        "failed_attempt": "Kurir gagal mengantar",
        "delivered": "Terkirim",
        "cancelled": "Dibatalkan",
        "stuck": "Tidak ada kabar selama {days} hari",
        "order": "Pesanan {number}",
        "source_failed_title": "Kurir: pembaruan pesanan berhenti",
        "source_failed": "{source} tidak berfungsi lagi: {error}",
    },
    "ms": {
        "out_for_delivery": "Dalam penghantaran hari ini",
        "failed_attempt": "Kurier gagal menghantar",
        "delivered": "Dihantar",
        "cancelled": "Dibatalkan",
        "stuck": "Tiada berita selama {days} hari",
        "order": "Pesanan {number}",
        "source_failed_title": "Kurir: kemas kini pesanan terhenti",
        "source_failed": "{source} tidak berfungsi lagi: {error}",
    },
    "vi": {
        "out_for_delivery": "Đang giao hôm nay",
        "failed_attempt": "Shipper giao không thành công",
        "delivered": "Đã giao",
        "cancelled": "Đã hủy",
        "stuck": "Không có cập nhật trong {days} ngày",
        "order": "Đơn hàng {number}",
        "source_failed_title": "Kurir: ngừng cập nhật đơn hàng",
        "source_failed": "{source} không còn hoạt động: {error}",
    },
    "zh-Hans": {
        "out_for_delivery": "今天派送中",
        "failed_attempt": "快递员派送失败",
        "delivered": "已签收",
        "cancelled": "已取消",
        "stuck": "已 {days} 天没有更新",
        "order": "订单 {number}",
        "source_failed_title": "Kurir：订单更新已停止",
        "source_failed": "{source} 已停止工作：{error}",
    },
}


def _texts(lang: str) -> dict[str, str]:
    if lang in TEXTS:
        return TEXTS[lang]
    if lang.startswith("zh"):
        return TEXTS["zh-Hans"]
    return TEXTS.get(lang.split("-")[0], TEXTS["en"])


def _items_label(items: list[str]) -> str:
    if not items:
        return ""
    first = items[0] if len(items[0]) <= 60 else items[0][:57] + "..."
    return first if len(items) == 1 else f"{first} +{len(items) - 1}"


def build_message(lang: str, event: dict[str, Any], enabled: Iterable[str]) -> tuple[str, str] | None:
    """Title and text for one event, or None when it is not a selected kind of news."""
    enabled = set(enabled)
    t = _texts(lang)
    kind = event.get("kind", "order")
    if kind == "source_failed":
        if "source_failed" not in enabled:
            return None
        return t["source_failed_title"], t["source_failed"].format(source=event.get("source", ""), error=event.get("error", ""))
    if kind == "stuck":
        name = "stuck"
        line = t["stuck"].format(days=event.get("days", ""))
    else:
        name = event.get("state", "")
        if name not in ORDER_STATE_EVENTS:
            return None
        line = t[name]
    if name not in enabled:
        return None
    shop = SHOP_LABELS.get(event.get("shop", ""), event.get("shop", ""))
    items = _items_label(list(event.get("items") or []))
    title = f"{shop}: {items}" if items else shop
    return title, f"{line} · {t['order'].format(number=event.get('order_number', ''))}"


async def async_setup(hass: Any, entry: Any) -> None:
    """Send the selected kinds of news to the selected notify services."""
    from homeassistant.core import Event, callback
    from homeassistant.helpers.start import async_at_started

    # While Home Assistant starts, the notify services may still be missing: keep the news until they are there.
    waiting: list[dict[str, Any]] | None = []

    async def _send(event_data: dict[str, Any]) -> None:
        targets = list(entry.options.get(CONF_NOTIFY_TARGETS) or [])
        if not targets:
            return
        enabled = entry.options.get(CONF_NOTIFY_EVENTS) or DEFAULT_NOTIFY_EVENTS
        msg = build_message(hass.config.language or "en", event_data, enabled)
        if msg is None:
            return
        title, text = msg
        for target in targets:
            domain, _, service = target.partition(".")
            if domain != "notify" or not service or not hass.services.has_service("notify", service):
                _LOGGER.warning("Kurir cannot notify %s: no such notify service", target)
                continue
            try:
                await hass.services.async_call("notify", service, {"title": title, "message": text}, blocking=False)
            except Exception as err:  # noqa: BLE001 - one broken target must not stop the others
                _LOGGER.warning("Kurir could not notify %s: %s", target, err)

    @callback
    def _tell(event_data: dict[str, Any]) -> None:
        if waiting is not None:
            waiting.append(event_data)
        else:
            hass.async_create_task(_send(event_data))

    @callback
    def _started(_hass: Any) -> None:
        nonlocal waiting
        news, waiting = waiting or [], None
        for event_data in news:
            _tell(event_data)

    @callback
    def _on_order(event: Event) -> None:
        if event.data.get("previous_state") == event.data.get("state"):
            return
        _tell(dict(event.data, kind="order"))

    @callback
    def _on_other(event: Event) -> None:
        _tell(dict(event.data))

    entry.async_on_unload(hass.bus.async_listen(EVENT_ORDER_UPDATE, _on_order))
    entry.async_on_unload(hass.bus.async_listen(EVENT_SOURCE_FAILED, _on_other))
    entry.async_on_unload(hass.bus.async_listen(EVENT_ORDER_STUCK, _on_other))
    entry.async_on_unload(async_at_started(hass, _started))
