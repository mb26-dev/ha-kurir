"""Home Assistant glue for the Kurir Companion app: ask it to sync, read its results and the shop pushes."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.start import async_at_started
from homeassistant.util import dt as dt_util

from .companion import ANSWER_WAIT, DISCOVER_HOURS, ORDER_TO_PARCEL, SYNC_HOURS_ALL, PendingSyncs, companion_to_updates, open_items, push_sync, push_to_update, sync_command
from .notify_orders import EVENT_SOURCE_FAILED

if TYPE_CHECKING:
    from .coordinator import KurirCoordinator

_LOGGER = logging.getLogger(__name__)

EVENT_COMMAND = "kurir_companion_command"
EVENT_SYNC = "kurir_companion_sync"
EVENT_PUSH = "kurir_companion_notification"
APP_SHOPS = ("lazada", "shopee")
SYNC_MINUTE = 5
PUSH_SYNC_GAP = timedelta(minutes=10)
FAILS_FOR_ALERT = 3
# After a restart Home Assistant does not know the tablet until it reports, and a sleeping one takes its time.
APP_KNOWN_FOR = timedelta(days=3)
# Time for the app to connect and to deliver a result from before the restart.
START_WAIT = timedelta(seconds=90)


class CompanionLink:
    """Hourly syncs of shops with open orders, plus one after a shop push."""

    def __init__(self, hass: HomeAssistant, coordinator: KurirCoordinator) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self.fails: dict[str, int] = {shop: 0 for shop in APP_SHOPS}
        self.last_request: dict[str, datetime] = {}
        self.pending = PendingSyncs()
        self._timers: dict[str, Any] = {}

    def app_present(self) -> bool:
        if any(s.entity_id.startswith("sensor.kurir_companion_") for s in self.hass.states.async_all("sensor")):
            return True
        since = dt_util.utcnow() - APP_KNOWN_FOR
        return any(at > since for shop in APP_SHOPS if (at := self._last_answer(shop)))

    def _last_answer(self, shop: str) -> datetime | None:
        return dt_util.parse_datetime(self.coordinator.app_answers.get(shop) or "")

    @callback
    def async_start(self) -> list[Any]:
        return [
            async_track_time_change(self.hass, self._async_hourly, minute=SYNC_MINUTE, second=0),
            self.hass.bus.async_listen(EVENT_SYNC, self._async_on_sync),
            self.hass.bus.async_listen(EVENT_PUSH, self._async_on_push),
            self._stop_timers,
            async_at_started(self.hass, self._async_after_start),
        ]

    @callback
    def _async_after_start(self, _hass: HomeAssistant) -> None:
        """Make up for the sync of this hour when Home Assistant was down for it or its answer got lost."""
        now = dt_util.now()
        due = now.replace(minute=SYNC_MINUTE, second=0, microsecond=0)
        if now.hour not in SYNC_HOURS_ALL or now < due:
            # Nothing missed: the hourly sync is still to come.
            return

        @callback
        def _check(_now: Any) -> None:
            self._timers.pop("start", None)
            hour = dt_util.now().hour
            for shop in APP_SHOPS:
                answer = self._last_answer(shop)
                if hour == due.hour and shop not in self._timers and (answer is None or answer < due):
                    self.request_sync(shop, discover=hour in DISCOVER_HOURS)

        self._timers["start"] = async_call_later(self.hass, START_WAIT, _check)

    @callback
    def _stop_timers(self) -> None:
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()

    def _app_busy(self) -> bool:
        """The app works on a command, or waits with it until nobody uses the tablet."""
        # A working app reports every minute; an older report is what is left of one that died during a sync.
        fresh = dt_util.utcnow() - ANSWER_WAIT
        return any(
            s.attributes.get("busy") and s.last_updated > fresh
            for s in self.hass.states.async_all("sensor") if s.entity_id.startswith("sensor.kurir_companion_")
        )

    @callback
    def _wait_for_answer(self, shop: str) -> None:
        if cancel := self._timers.pop(shop, None):
            cancel()

        @callback
        def _check(_now: Any) -> None:
            self._timers.pop(shop, None)
            discover = self.pending.retry(shop, dt_util.now().hour, self._app_busy())
            if discover is not None:
                _LOGGER.debug("No answer from the companion app, asking again for %s", shop)
                self.request_sync(shop, discover)

        self._timers[shop] = async_call_later(self.hass, ANSWER_WAIT, _check)

    @callback
    def request_sync(self, shop: str, discover: bool = False) -> bool:
        """Ask the app to sync one shop.

        Plain syncs only open the cards of orders Kurir still waits for. Discovery syncs read every
        card, so that new orders are found (Shopee sends no mail for most of them).
        """
        if not self.app_present():
            return False
        now = dt_util.utcnow()
        # A search for new orders that was never answered is made up for.
        discover = discover or self.pending.wants_discovery(shop)
        cmd = sync_command(shop, open_items(self.coordinator.orders, shop), discover, f"{now:%Y%m%d%H%M%S}")
        if cmd is None:
            # The last open order is closed: there is nothing left to ask for.
            self.pending.answered(shop)
            if cancel := self._timers.pop(shop, None):
                cancel()
            return False
        self.last_request[shop] = now
        self.pending.sent(shop, discover)
        self._wait_for_answer(shop)
        self.hass.bus.async_fire(EVENT_COMMAND, cmd)
        return True

    async def _async_hourly(self, _now: Any) -> None:
        # No syncs at night: the app wakes the tablet for each one.
        hour = dt_util.now().hour
        if hour not in SYNC_HOURS_ALL:
            return
        for shop in APP_SHOPS:
            if self.pending.hour_without_answer(shop, hour):
                self.hass.bus.async_fire(
                    EVENT_SOURCE_FAILED,
                    {"kind": "source_failed", "source": f"Kurir Companion ({shop})", "error": "the app does not answer (tablet off or no connection)"},
                )
            self.request_sync(shop, discover=hour in DISCOVER_HOURS)

    async def _async_on_sync(self, event: Event) -> None:
        data = dict(event.data)
        shop = str(data.get("shop") or "")
        if shop not in APP_SHOPS:
            return
        self.pending.answered(shop)
        if cancel := self._timers.pop(shop, None):
            cancel()
        await self.coordinator.async_app_answered(shop)
        if data.get("audio_after_sync"):
            # The shop app kept playing after the sync and keeps the tablet awake: worth a look.
            _LOGGER.warning("Kurir Companion: the %s app still played audio after a sync; tablet log: %s", shop, " / ".join(map(str, (data.get("log") or [])[-8:])))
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
        await self.coordinator.async_mark_app_seen(shop, [n for update in updates for n in update.order_numbers])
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
        wanted, full = push_sync(update, f"{data.get('title') or ''}\n{text}", dt_util.now().hour)
        last = self.last_request.get(shop)
        if wanted and (last is None or dt_util.utcnow() - last > PUSH_SYNC_GAP):
            self.request_sync(shop, discover=full)
