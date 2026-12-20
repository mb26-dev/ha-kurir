"""Home Assistant glue for the Kurir Companion app: ask it to sync, read its results and the shop pushes."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util

from .companion import ORDER_TO_PARCEL, companion_to_updates, open_items, push_to_update
from .notify_orders import EVENT_SOURCE_FAILED

if TYPE_CHECKING:
    from .coordinator import KurirCoordinator

_LOGGER = logging.getLogger(__name__)

EVENT_COMMAND = "kurir_companion_command"
EVENT_SYNC = "kurir_companion_sync"
EVENT_PUSH = "kurir_companion_notification"
APP_SHOPS = ("lazada", "shopee")
SYNC_MINUTE = 5
SYNC_HOURS = range(7, 22)
PUSH_SYNC_GAP = timedelta(minutes=10)
FAILS_FOR_ALERT = 3


class CompanionLink:
    """Hourly syncs of shops with open orders, plus one after a shop push."""

    def __init__(self, hass: HomeAssistant, coordinator: KurirCoordinator) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self.fails: dict[str, int] = {shop: 0 for shop in APP_SHOPS}
        self.last_request: dict[str, datetime] = {}

    def app_present(self) -> bool:
        return any(s.entity_id.startswith("sensor.kurir_companion_") for s in self.hass.states.async_all("sensor"))

    @callback
    def async_start(self) -> list[Any]:
        return [
            async_track_time_change(self.hass, self._async_hourly, minute=SYNC_MINUTE, second=0),
            self.hass.bus.async_listen(EVENT_SYNC, self._async_on_sync),
            self.hass.bus.async_listen(EVENT_PUSH, self._async_on_push),
        ]

    @callback
    def request_sync(self, shop: str) -> bool:
        """Ask the app to sync one shop, only when Kurir waits for orders of that shop."""
        items = open_items(self.coordinator.orders, shop)
        if not items or not self.app_present():
            return False
        now = dt_util.utcnow()
        self.last_request[shop] = now
        self.hass.bus.async_fire(
            EVENT_COMMAND,
            {"command": f"sync_{shop}", "request_id": f"kurir-{shop}-{now:%Y%m%d%H%M%S}", "open_items": items},
        )
        return True

    async def _async_hourly(self, _now: Any) -> None:
        # No syncs at night: the app wakes the tablet for each one.
        if dt_util.now().hour not in SYNC_HOURS:
            return
        for shop in APP_SHOPS:
            self.request_sync(shop)

    async def _async_on_sync(self, event: Event) -> None:
        data = dict(event.data)
        shop = str(data.get("shop") or "")
        if shop not in APP_SHOPS:
            return
        if data.get("ok") is False:
            if not data.get("skipped"):
                self.fails[shop] += 1
                if self.fails[shop] == FAILS_FOR_ALERT:
                    self.hass.bus.async_fire(
                        EVENT_SOURCE_FAILED,
                        {"kind": "source_failed", "source": f"Kurir Companion ({shop})", "error": str(data.get("error") or "")[:200]},
                    )
            return
        self.fails[shop] = 0
        updates, parcels = companion_to_updates(data, dt_util.now().replace(microsecond=0).isoformat())
        for update in updates:
            await self.coordinator.async_apply_order_update(update)
        for parcel in parcels:
            tn = parcel["tracking_number"]
            # Only parcels Kurir already tracks; a number alone never creates an order or a parcel.
            if tn not in self.coordinator.parcels or not parcel["events"]:
                continue
            events = [{"event": e["event"], "time": e["time"], "location": e["location"]} for e in parcel["events"]]
            try:
                await self.coordinator.async_import_events(
                    tn, events, status=parcel["status"], source="Kurir Companion", shop=shop
                )
            except ValueError as err:
                _LOGGER.debug("Companion timeline for %s not imported: %s", tn, err)

    async def _async_on_push(self, event: Event) -> None:
        data = dict(event.data)
        shop = str(data.get("shop") or "")
        if shop not in APP_SHOPS:
            return
        text = "\n".join(str(data.get(k) or "") for k in ("text", "big_text", "sub_text")) + "\n" + "\n".join(data.get("lines") or [])
        known = {o.order_number.upper(): "order" for o in self.coordinator.orders.orders.values() if o.shop == shop}
        known.update({tn: "tracking" for tn in self.coordinator.parcels})
        now = dt_util.now().replace(microsecond=0).isoformat()
        update = push_to_update(shop, str(data.get("title") or ""), text, known, now)
        if update is not None and update.order_numbers:
            await self.coordinator.async_apply_order_update(update)
        elif update is not None:
            tn = update.tracking_numbers[0]
            await self.coordinator.async_import_events(
                tn,
                [{"event": str(data.get("title") or update.state), "time": str(data.get("posted") or now), "location": ""}],
                status=ORDER_TO_PARCEL.get(update.state, ""),
                source="Shop push",
                shop=shop,
            )
        last = self.last_request.get(shop)
        if last is None or dt_util.utcnow() - last > PUSH_SYNC_GAP:
            self.request_sync(shop)
