"""Data coordinator for Kurir: keeps the parcel list and polls the couriers."""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .carriers import (
    CourierBlocked,
    CourierError,
    CourierNotFound,
    CourierUnreachable,
    TrackResult,
    carrier_for,
    detect_carrier,
    fetch_cainiao,
    fetch_etrackings,
    fetch_flash,
    fetch_spx,
    default_shop,
    imported_track,
    merge_tracks,
    normalize_tracking_number,
    resolve_alias,
    status_from_text,
    spx_country,
)
from .notify_orders import EVENT_ORDER_STUCK
from .ai_names import async_translate, naming_requests
from .orders import Order, OrderBook, OrderUpdate, migrate_store, order_key, order_rows
from .polling import FAST_POLL, closed_parcels, covered_by_app, fast_cainiao, fast_spx, maybe_spx
from .quota import day_allows, quota_period_end, quota_period_start
from .const import (
    CONF_AI_TASK,
    CONF_STUCK_DAYS,
    STUCK_DAYS,
    CAINIAO_MAX_BATCH,
    CARRIER_CAINIAO,
    CARRIER_FLASH,
    CARRIER_NAMES,
    CARRIER_SPX,
    CONF_COUNTRY,
    CONF_ETRACKINGS_KEY,
    CONF_ETRACKINGS_MONTHLY_LIMIT,
    CONF_ETRACKINGS_RESET_DAY,
    CONF_ETRACKINGS_SECRET,
    CONF_KEEP_DELIVERED_DAYS,
    CONF_SCAN_INTERVAL,
    DEFAULT_ETRACKINGS_MONTHLY_LIMIT,
    DEFAULT_ETRACKINGS_RESET_DAY,
    DEFAULT_KEEP_DELIVERED_DAYS,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    ETRACKINGS_COURIERS,
    EVENT_ORDER_UPDATE,
    EVENT_PARCEL_UPDATE,
    FLASH_HOSTS,
    FLASH_MAX_BATCH,
    SPX_HOSTS,
    STATUS_DELIVERED,
    STATUS_FAILED_ATTEMPT,
    STATUS_RETURNED,
    STATUS_PENDING,
    STATUS_UNKNOWN,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

# A parcel is sent to the paid eTrackings fallback at most this often.
ETRACKINGS_MIN_GAP = timedelta(hours=6)
# A parcel eTrackings did not know is not asked again before this.
ETRACKINGS_NOT_FOUND_GAP = timedelta(hours=24)
# Closed orders are kept this long. Much longer than mails are searched, so that none comes back as a new order.
KEEP_ORDERS_DAYS = 180


class KurirCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """Holds all parcels of one Kurir entry and refreshes them."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        minutes = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN))
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=minutes),
            config_entry=entry,
        )
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.parcels: dict[str, dict[str, Any]] = {}
        self.etrackings_usage: dict[str, Any] = {"month": "", "count": 0}
        self.flash_blocked = False
        self.last_errors: list[str] = []
        self._removal_listeners: list[Any] = []
        self.orders = OrderBook()
        self._naming = False
        self._named: set[str] = set()
        self.mail_poller: Any = None
        self.companion: Any = None
        self._stuck_sent: set[str] = set()
        self.closed = False
        # Last answer of the companion app, by shop (ISO).
        self.app_answers: dict[str, str] = {}

    # ------------------------------------------------------------------ config

    @property
    def country(self) -> str:
        return self.config_entry.data.get(CONF_COUNTRY, "th")

    @property
    def etrackings_key(self) -> tuple[str, str] | None:
        opts, data = self.config_entry.options, self.config_entry.data
        if CONF_ETRACKINGS_KEY in opts:
            key = opts.get(CONF_ETRACKINGS_KEY) or ""
            secret = opts.get(CONF_ETRACKINGS_SECRET) or ""
        else:
            key = data.get(CONF_ETRACKINGS_KEY) or ""
            secret = data.get(CONF_ETRACKINGS_SECRET) or ""
        return (key, secret) if key and secret else None

    @property
    def etrackings_limit(self) -> int:
        return int(self.config_entry.options.get(CONF_ETRACKINGS_MONTHLY_LIMIT, DEFAULT_ETRACKINGS_MONTHLY_LIMIT))

    @property
    def etrackings_reset_day(self) -> int:
        return int(self.config_entry.options.get(CONF_ETRACKINGS_RESET_DAY, DEFAULT_ETRACKINGS_RESET_DAY))

    @property
    def stuck_days(self) -> dict[str, int]:
        return dict(STUCK_DAYS, **(self.config_entry.options.get(CONF_STUCK_DAYS) or {}))

    def order_rows(self) -> list[dict[str, Any]]:
        """Orders for the sensor and the card."""
        tracks = {tn: p.get("track") or {} for tn, p in self.parcels.items()}
        return order_rows(self.orders, tracks, dt_util.now().isoformat(), self.keep_delivered_days, self.stuck_days)

    def _check_stuck(self) -> None:
        """Tell once per quiet spell when an order has had no news for too long."""
        now = dt_util.now().isoformat()
        days = self.stuck_days
        stuck = {f"{o.key}@{o.last_activity or o.state_since}": o for o in self.orders.orders.values() if self.orders.stuck(o, now, days)}
        self._stuck_sent &= set(stuck)
        for mark, order in stuck.items():
            if mark in self._stuck_sent:
                continue
            self._stuck_sent.add(mark)
            self.hass.bus.async_fire(
                EVENT_ORDER_STUCK,
                {
                    "kind": "stuck",
                    "shop": order.shop,
                    "order_number": order.order_number,
                    "state": order.state,
                    "items": [i.name for i in order.items if not i.cancelled],
                    "days": days.get(order.shop, 7),
                },
            )

    @property
    def keep_delivered_days(self) -> int:
        return int(self.config_entry.options.get(CONF_KEEP_DELIVERED_DAYS, DEFAULT_KEEP_DELIVERED_DAYS))

    # ----------------------------------------------------------------- storage

    async def async_load(self) -> None:
        """Load parcels from storage."""
        stored = migrate_store(await self._store.async_load())
        self.parcels = stored.get("parcels", {})
        self.orders = OrderBook.from_dict(stored.get("order_book"))
        for parcel in self.parcels.values():
            track = parcel.get("track")
            if track:
                parcel["track"] = TrackResult.from_dict(track).as_dict()
        self.etrackings_usage = stored.get("etrackings_usage", {"month": "", "count": 0})
        self._stuck_sent = set(stored.get("stuck_sent") or [])
        self.app_answers = dict(stored.get("app_answers") or {})
        self.orders.recheck(*self._scans())

    @callback
    def async_close(self) -> None:
        """The entry is unloaded: a task that is still running must not overwrite what its successor stores."""
        self.closed = True

    async def _async_save(self) -> None:
        if self.closed:
            return
        await self._store.async_save(
            {
                "version": 2,
                "parcels": self.parcels,
                "etrackings_usage": self.etrackings_usage,
                "order_book": self.orders.as_dict(),
                "stuck_sent": sorted(self._stuck_sent),
                "app_answers": self.app_answers,
            }
        )

    async def async_remove_store(self) -> None:
        """Delete the storage file (entry removed)."""
        await self._store.async_remove()

    # ----------------------------------------------------------------- parcels

    @callback
    def async_add_removal_listener(self, listener: Any) -> None:
        """Register a callback(tracking_number) that runs when a parcel is removed."""
        self._removal_listeners.append(listener)

    async def async_add_parcel(
        self, tracking_number: str, name: str = "", carrier: str | None = None, shop: str = ""
    ) -> bool:
        """Add a parcel. Returns False if it was already tracked (its name and shop are updated)."""
        tn = normalize_tracking_number(tracking_number)
        if not tn:
            raise ValueError("Empty tracking number")
        carrier = carrier or detect_carrier(tn)
        if not carrier:
            raise ValueError(
                f"Cannot tell the courier of {tn}; pass carrier "
                f"(flash, spx, cainiao, or an eTrackings courier: {', '.join(sorted(ETRACKINGS_COURIERS))})"
            )
        if tn in self.parcels:
            if name or shop:
                if name:
                    self.parcels[tn]["name"] = name
                if shop:
                    self.parcels[tn]["shop"] = shop
                await self._async_save()
                self.async_update_listeners()
            return False
        self.parcels[tn] = {
            "tracking_number": tn,
            "name": name or tn,
            "carrier": carrier,
            "shop": shop,
            "added": dt_util.utcnow().isoformat(),
            "track": None,
            "etrackings_last": "",
        }
        await self._async_save()
        self.async_update_listeners()
        await self.async_request_refresh()
        return True

    async def async_remove_parcel(self, tracking_number: str) -> bool:
        """Stop tracking a parcel."""
        tn = normalize_tracking_number(tracking_number)
        if tn not in self.parcels:
            return False
        self.parcels.pop(tn)
        await self._async_save()
        for listener in self._removal_listeners:
            listener(tn)
        self.async_update_listeners()
        return True

    async def async_import_events(
        self,
        tracking_number: str,
        events: list[dict[str, Any]],
        carrier: str | None = None,
        name: str = "",
        status: str = "",
        source: str = "Kurir Companion",
        shop: str = "",
    ) -> dict[str, Any]:
        """Merge a timeline read by another source (e.g. the Kurir Companion app).

        The parcel is added if it is not tracked yet. The courier API and eTrackings
        stay active; their events and the imported ones are merged.
        """
        tn = resolve_alias(self.parcels, tracking_number)
        if not tn:
            raise ValueError("Empty tracking number")
        added = False
        if tn not in self.parcels:
            carrier = carrier or detect_carrier(tn) or "other"
            self.parcels[tn] = {
                "tracking_number": tn,
                "name": name or tn,
                "carrier": carrier,
                "shop": shop,
                "added": dt_util.utcnow().isoformat(),
                "track": None,
                "etrackings_last": "",
            }
            added = True
        elif name and self.parcels[tn].get("name") in ("", tn):
            self.parcels[tn]["name"] = name
        if shop:
            self.parcels[tn]["shop"] = shop
        parcel = self.parcels[tn]
        new = imported_track(tn, parcel["carrier"], events, status, source, dt_util.get_default_time_zone())
        old_dict = parcel.get("track") or {}
        merged = merge_tracks(self.track_of(tn), new)
        parcel["track"] = merged.as_dict()
        parcel["imported_last"] = dt_util.utcnow().isoformat()
        if old_dict.get("status") != merged.status or old_dict.get("time") != merged.time:
            self._fire_event(parcel, old_dict.get("status"), merged)
            self._recheck_orders()
        await self._async_save()
        self.async_update_listeners()
        return {"added": added, "status": merged.status, "events": len(merged.events)}

    async def async_app_answered(self, shop: str) -> None:
        """Remember the answer, so that a restart of Home Assistant neither forgets the app nor repeats the sync."""
        self.app_answers[shop] = dt_util.utcnow().isoformat()
        await self._async_save()

    async def async_mark_app_seen(self, shop: str, order_numbers: list[str]) -> None:
        """The companion app has just read these orders: their parcels need no paid fallback for now."""
        now = dt_util.utcnow().isoformat()
        seen = False
        for number in order_numbers:
            order = self.orders.orders.get(order_key(shop, number))
            for tn in order.parcels if order else ():
                if tn in self.parcels:
                    self.parcels[tn]["app_seen"] = now
                    seen = True
        if seen:
            await self._async_save()

    def track_of(self, tracking_number: str) -> TrackResult | None:
        """Last known tracking state of a parcel."""
        parcel = self.parcels.get(tracking_number) or {}
        track = parcel.get("track")
        return TrackResult.from_dict(track) if track else None

    # ----------------------------------------------------------------- polling

    def _etrackings_period(self) -> None:
        """Start a new usage count when the eTrackings quota period has renewed."""
        today = dt_util.now().date()
        start = quota_period_start(today, self.etrackings_reset_day)
        key = start.isoformat()
        stored = self.etrackings_usage.get("month") or ""
        count = int(self.etrackings_usage.get("count", 0))
        reset_day = self.etrackings_reset_day
        if stored == key:
            return
        if len(stored) == 7 and stored == today.strftime("%Y-%m"):
            # 0.1.x counted per calendar month: keep this month's count.
            self.etrackings_usage = {"month": key, "count": count, "reset_day": reset_day}
            return
        if self.etrackings_usage.get("reset_day", DEFAULT_ETRACKINGS_RESET_DAY) != reset_day:
            # The renewal day was changed in the options: same requests, new period boundaries.
            self.etrackings_usage = {"month": key, "count": count, "reset_day": reset_day}
            return
        self.etrackings_usage = {"month": key, "count": 0, "reset_day": reset_day}

    @property
    def etrackings_period_end(self) -> str:
        """Day the current eTrackings quota renews (ISO date)."""
        self._etrackings_period()
        start = date.fromisoformat(self.etrackings_usage["month"])
        return quota_period_end(start, self.etrackings_reset_day).isoformat()

    async def async_set_etrackings_usage(self, used: int) -> None:
        """Set the requests already used in the current quota period.

        For requests Kurir did not make itself (the same key used elsewhere).
        The number is replaced by 0 automatically when the quota renews.
        """
        self._etrackings_period()
        self.etrackings_usage["count"] = max(0, int(used))
        self.etrackings_usage.pop("day", None)
        await self._async_save()
        self.async_update_listeners()

    @property
    def etrackings_today(self) -> str:
        """Requests used today and today's share of the quota, e.g. 1/2."""
        # First: this starts a new count on a new day.
        self._etrackings_allowed()
        return f"{self.etrackings_usage.get('day_count', 0)}/{self.etrackings_usage.get('day_quota', 0)}"

    def _etrackings_allowed(self) -> bool:
        self._etrackings_period()
        if self.etrackings_key is None or self.etrackings_usage["count"] >= self.etrackings_limit:
            return False
        return day_allows(
            self.etrackings_usage, dt_util.now().date(), self.etrackings_limit, date.fromisoformat(self.etrackings_period_end)
        )

    async def _query_etrackings(self, session: Any, tn: str, carrier: str) -> TrackResult | None:
        parcel = self.parcels.get(tn)
        if parcel is None or tn in closed_parcels(self.parcels, self.orders.orders.values()):
            return None
        if covered_by_app(parcel, dt_util.utcnow()):
            return None
        last = _parse(parcel.get("etrackings_last") or "")
        if last and dt_util.utcnow() - last < ETRACKINGS_MIN_GAP:
            return None
        not_found = _parse(parcel.get("etrackings_not_found") or "")
        if not_found and dt_util.utcnow() - not_found < ETRACKINGS_NOT_FOUND_GAP:
            return None
        if not self._etrackings_allowed():
            return None
        courier_key = ETRACKINGS_COURIERS.get(carrier)
        if not courier_key:
            return None
        key, secret = self.etrackings_key  # type: ignore[misc]
        before = parcel.get("etrackings_last") or ""
        parcel["etrackings_last"] = dt_util.utcnow().isoformat()
        # Counted before the request, so that parallel calls cannot use more than the quota.
        usage = self.etrackings_usage
        usage["count"] += 1
        usage["day_count"] = int(usage.get("day_count", 0)) + 1
        try:
            result = await fetch_etrackings(session, key, secret, courier_key, tn, carrier)
        except CourierUnreachable:
            usage["count"] -= 1
            usage["day_count"] -= 1
            parcel["etrackings_last"] = before
            raise
        except CourierNotFound:
            # Not known yet: step back for a day so the daily allowance goes to parcels with data.
            parcel["etrackings_not_found"] = dt_util.utcnow().isoformat()
            _LOGGER.debug("eTrackings does not know %s yet; trying again in a day", tn)
            return None
        parcel.pop("etrackings_not_found", None)
        return result

    def _cleanup_delivered(self) -> list[str]:
        """Drop parcels delivered or returned longer ago than the keep period."""
        days = self.keep_delivered_days
        if days <= 0:
            return []
        cutoff = dt_util.utcnow() - timedelta(days=days)
        closed = closed_parcels(self.parcels, self.orders.orders.values())
        old: list[str] = []
        for tn, parcel in self.parcels.items():
            track = parcel.get("track") or {}
            if track.get("status") not in (STATUS_DELIVERED, STATUS_RETURNED) and tn not in closed:
                continue
            when = _parse(track.get("delivered_at") or track.get("time") or parcel.get("added") or "")
            if when and when < cutoff:
                old.append(tn)
        return old

    @callback
    def async_start_fast_poll(self) -> Any:
        """Ask for parcels that are with the driver, or about to be, more often than for the others."""
        return async_track_time_interval(self.hass, self._async_fast_poll, FAST_POLL, name="Kurir fast poll")

    async def _async_fast_poll(self, _now: Any) -> None:
        hour = dt_util.now().hour
        cainiao = fast_cainiao(self.parcels, self.orders.orders.values(), hour)
        spx = fast_spx(self.parcels, hour)
        if not cainiao and not spx:
            return
        session = async_get_clientsession(self.hass)
        results: dict[str, TrackResult] = {}
        errors: list[str] = []
        if cainiao:
            try:
                results.update(await fetch_cainiao(session, cainiao[:CAINIAO_MAX_BATCH]))
            except (CourierBlocked, CourierError) as err:
                errors.append(str(err))
        await self._fetch_spx(session, spx, results, errors)
        if errors:
            _LOGGER.debug("Fast poll failed, the hourly one goes on: %s", errors)
        if self._apply_results(results):
            self._recheck_orders()
            await self._async_save()
            self.async_update_listeners()

    async def _fetch_spx(self, session: Any, numbers: list[str], results: dict[str, TrackResult], errors: list[str]) -> None:
        """Shopee Express: one request per parcel, on the SPX host of its country."""
        for tn in numbers:
            try:
                res = await fetch_spx(session, SPX_HOSTS[spx_country(tn, self.country)], tn)
            except (CourierBlocked, CourierError) as err:
                errors.append(str(err))
                continue
            if res:
                results[tn] = res

    async def _find_spx_parcels(self, session: Any, errors: list[str]) -> dict[str, TrackResult]:
        """Shopee's parcels inside Thailand: Shopee Express knows its own ones, the others stay with Flash Express."""
        unclear = maybe_spx(self.parcels)
        found: dict[str, TrackResult] = {}
        failed: list[str] = []
        await self._fetch_spx(session, unclear, found, failed)
        errors.extend(failed)
        for tn in unclear:
            parcel = self.parcels.get(tn)
            if parcel is None:
                continue
            if not failed:
                parcel["spx_checked"] = True
            if tn in found:
                parcel["carrier"] = CARRIER_SPX
                if parcel.get("track"):
                    parcel["track"]["carrier"] = CARRIER_SPX
        # A delivered parcel only gets its courier's name: its data is final and must not be announced again.
        return {
            tn: res for tn, res in found.items() if tn in self.parcels
            and (self.parcels[tn].get("track") or {}).get("status") != STATUS_DELIVERED
        }

    def _scans(self) -> tuple[dict[str, tuple[str, str]], str, set[str]]:
        """What OrderBook.recheck needs: the newest event of each parcel, now, parcels with a failed attempt."""
        tracks = {tn: p["track"] for tn, p in self.parcels.items() if p.get("track")}
        newest = {tn: (t.get("time") or "", t.get("event") or "") for tn, t in tracks.items()}
        failed = {
            tn
            for tn, t in tracks.items()
            if any(status_from_text(e.get("event") or "") == STATUS_FAILED_ATTEMPT for e in t.get("events") or [])
        }
        return newest, dt_util.now().isoformat(), failed

    def _recheck_orders(self) -> None:
        for order, previous in self.orders.recheck(*self._scans()):
            self._fire_order_event(order, previous, "courier")

    def _apply_results(self, results: dict[str, TrackResult]) -> bool:
        """Merge courier answers into the parcels. True when one of them has news."""
        news = False
        for tn, res in results.items():
            parcel = self.parcels.get(tn)
            if parcel is None:
                continue
            old = parcel.get("track") or {}
            merged = merge_tracks(self.track_of(tn), res)
            parcel["track"] = merged.as_dict()
            if old.get("status") != merged.status or old.get("time") != merged.time:
                news = True
                self._fire_event(parcel, old.get("status"), merged)
            if merged.alias and merged.alias in self.parcels and merged.alias != tn:
                news = True
                self._merge_alias(tn, merged.alias)
        return news

    def _merge_alias(self, tn: str, second: str) -> None:
        """A mail named the local courier's number before Cainiao did: the two parcels are one."""
        gone = self.parcels.pop(second)
        for order, previous in self.orders.merge_parcel(second, tn, dt_util.now().isoformat()):
            self._fire_order_event(order, previous, "courier")
        if gone.get("track"):
            self._apply_results({tn: replace(TrackResult.from_dict(gone["track"]), tracking_number=tn, alias=second)})
        for listener in self._removal_listeners:
            listener(second)

    def _close_delivered_parcels(self) -> None:
        """The shop says that an order has arrived: its parcel has, too, even when the courier is late."""
        for tn, when in self.orders.delivered_parcels().items():
            parcel = self.parcels.get(tn)
            if parcel is None or (parcel.get("track") or {}).get("status") == STATUS_DELIVERED:
                continue
            shop = imported_track(tn, parcel["carrier"], [{"event": "Delivered", "time": when}], STATUS_DELIVERED, "Shop")
            self._apply_results({tn: shop})

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        """Poll all couriers for the parcels that are not delivered yet."""
        for tn in self._cleanup_delivered():
            self.parcels.pop(tn, None)
            for listener in self._removal_listeners:
                listener(tn)

        session = async_get_clientsession(self.hass)
        errors: list[str] = []
        results: dict[str, TrackResult] = {}
        open_parcels = {
            tn: p for tn, p in self.parcels.items() if (p.get("track") or {}).get("status") != STATUS_DELIVERED
        }

        results.update(await self._find_spx_parcels(session, errors))

        # Flash Express: one batch request for up to 20 numbers.
        flash = [tn for tn, p in open_parcels.items() if p["carrier"] == CARRIER_FLASH]
        flash_host = FLASH_HOSTS.get(self.country) or FLASH_HOSTS["th"]
        self.flash_blocked = False
        for start in range(0, len(flash), FLASH_MAX_BATCH):
            batch = flash[start : start + FLASH_MAX_BATCH]
            try:
                results.update(await fetch_flash(session, flash_host, batch))
            except CourierBlocked:
                self.flash_blocked = True
                _LOGGER.debug("Flash Express answered with its browser check; trying eTrackings if configured")
                for tn in sorted(
                    batch,
                    key=lambda n: (
                        bool(self.parcels.get(n, {}).get("etrackings_not_found")),
                        self.parcels.get(n, {}).get("etrackings_last") or "",
                    ),
                ):
                    try:
                        res = await self._query_etrackings(session, tn, CARRIER_FLASH)
                    except CourierError as err:
                        errors.append(str(err))
                        break
                    if res:
                        results[tn] = res
            except CourierError as err:
                errors.append(str(err))

        spx = [tn for tn, p in open_parcels.items() if p["carrier"] == CARRIER_SPX and tn not in results]
        await self._fetch_spx(session, spx, results, errors)

        # Cainiao (AliExpress): one batch request for up to 10 numbers, no key.
        cainiao = [tn for tn, p in open_parcels.items() if p["carrier"] == CARRIER_CAINIAO]
        for start in range(0, len(cainiao), CAINIAO_MAX_BATCH):
            batch = cainiao[start : start + CAINIAO_MAX_BATCH]
            try:
                results.update(await fetch_cainiao(session, batch))
            except (CourierBlocked, CourierError) as err:
                errors.append(str(err))

        # Everything else goes through eTrackings, if a key is configured.
        for tn, parcel in open_parcels.items():
            if parcel["carrier"] in (CARRIER_FLASH, CARRIER_SPX, CARRIER_CAINIAO) or parcel["carrier"] not in ETRACKINGS_COURIERS:
                continue
            try:
                res = await self._query_etrackings(session, tn, parcel["carrier"])
            except CourierError as err:
                errors.append(str(err))
                continue
            if res:
                results[tn] = res

        self._apply_results(results)
        self._recheck_orders()

        self.last_errors = errors
        self._check_stuck()
        self.orders.prune(dt_util.now().isoformat(), max(KEEP_ORDERS_DAYS, self.keep_delivered_days), set(self.parcels))
        if errors:
            _LOGGER.debug("Kurir update finished with errors: %s", errors)
        await self._async_save()
        return self.parcels

    # ----------------------------------------------------------------- orders

    async def async_apply_order_update(self, update: OrderUpdate) -> list[tuple[Order, str]]:
        """Apply what a source (mail, companion app, shop push) says about orders.

        Orders are only created or matched by their order number; tracking numbers from the same
        source are linked to them and tracked as parcels. Saved before returning, so a caller may
        mark its source item (e.g. a mail) as processed afterwards.
        """
        if self.closed:
            return []
        now = dt_util.now().isoformat()
        # A parcel that is known by its other number stays one parcel.
        update = replace(update, tracking_numbers=[resolve_alias(self.parcels, tn) for tn in update.tracking_numbers])
        changed = self.orders.apply(update, now)
        name = update.items[0].name if update.items else ""
        for number in update.order_numbers:
            order = self.orders.orders.get(order_key(update.shop, number.strip()))
            if order and order.items:
                # The order's own (readable) name, not the text of this source.
                name = order.items[0].name
                break
        added = False
        for tn in update.tracking_numbers:
            norm = normalize_tracking_number(tn)
            if not norm:
                continue
            linked = any(norm in order.parcels for order in self.orders.orders.values())
            carrier = carrier_for(norm, update.shop) if linked else detect_carrier(norm)
            if norm not in self.parcels and carrier:
                self.parcels[norm] = {
                    "tracking_number": norm,
                    "name": name or norm,
                    "carrier": carrier,
                    "shop": update.shop,
                    "added": dt_util.utcnow().isoformat(),
                    "track": None,
                    "etrackings_last": "",
                }
                added = True
            parcel = self.parcels.get(norm)
            if parcel is None:
                continue
            if update.shop and not parcel.get("shop"):
                parcel["shop"] = update.shop
            status = (parcel.get("track") or {}).get("status")
            if status:
                changed += self.orders.apply_parcel_state(norm, status, now)
        seen: set[str] = set()
        for order, previous in changed:
            if order.key not in seen:
                seen.add(order.key)
                self._fire_order_event(order, previous, update.source)
        self._close_delivered_parcels()
        await self._async_save()
        self.async_update_listeners()
        if added:
            await self.async_request_refresh()
        self.config_entry.async_create_background_task(self.hass, self.async_name_items(), "kurir_name_items")
        return changed

    async def async_remove_order(self, shop: str, order_number: str) -> bool:
        """Forget a wrong order. True when it was there."""
        if not self.orders.remove(shop, order_number):
            return False
        await self._async_save()
        self.async_update_listeners()
        return True

    async def async_name_items(self) -> None:
        """Give stored items without a readable name (import, companion app) an English name.

        Only when an AI task entity is set. Each order is asked once per run of Home Assistant,
        so a failing or unhelpful AI is not asked again and again.
        """
        entity_id = self.config_entry.options.get(CONF_AI_TASK) or ""
        if not entity_id or self._naming:
            return
        self._naming = True
        try:
            renamed = False
            for request in naming_requests(self.orders.orders.values()):
                key = f"{request.shop}:{request.order_numbers[0]}"
                if key in self._named:
                    continue
                self._named.add(key)
                named = await async_translate(self.hass, entity_id, request, "")
                renamed = self.orders.rename_items(named) or renamed
            if renamed:
                await self._async_save()
                self.async_update_listeners()
        finally:
            self._naming = False

    def _on_parcel_status(self, tracking_number: str, status: str) -> None:
        now = dt_util.now().isoformat()
        for order, previous in self.orders.apply_parcel_state(tracking_number, status, now):
            self._fire_order_event(order, previous, "courier")

    def _fire_order_event(self, order: Order, previous: str, source: str) -> None:
        self.hass.bus.async_fire(
            EVENT_ORDER_UPDATE,
            {
                "shop": order.shop,
                "order_number": order.order_number,
                "state": order.state,
                "previous_state": previous,
                "items": [i.name for i in order.items if not i.cancelled],
                "tracking_numbers": list(order.parcels),
                "source": source,
            },
        )

    def _fire_event(self, parcel: dict[str, Any], previous_status: str | None, res: TrackResult) -> None:
        self.hass.bus.async_fire(
            EVENT_PARCEL_UPDATE,
            {
                "tracking_number": res.tracking_number,
                "name": parcel.get("name") or res.tracking_number,
                "carrier": res.carrier,
                "carrier_name": CARRIER_NAMES.get(res.carrier, res.carrier),
                "status": res.status,
                "previous_status": previous_status,
                "event": res.event,
                "location": res.location,
                "time": res.time,
            },
        )
        if previous_status != res.status:
            self._on_parcel_status(res.tracking_number, res.status)

    # ----------------------------------------------------------------- summary

    def summary(self) -> list[dict[str, Any]]:
        """Compact parcel list for the summary sensor and the card."""
        rows: list[dict[str, Any]] = []
        for tn, parcel in self.parcels.items():
            track = parcel.get("track") or {}
            rows.append(
                {
                    "tracking_number": tn,
                    "name": parcel.get("name") or tn,
                    "carrier": parcel.get("carrier"),
                    "carrier_name": CARRIER_NAMES.get(parcel.get("carrier") or "", parcel.get("carrier")),
                    "status": track.get("status") or (STATUS_PENDING if track == {} else STATUS_UNKNOWN),
                    "step": track.get("step", 1),
                    "event": track.get("event", ""),
                    "location": track.get("location", ""),
                    "time": track.get("time", ""),
                    "delivered_at": track.get("delivered_at", ""),
                    "events": (track.get("events") or [])[:8],
                    "source": track.get("source", ""),
                    "shop": parcel_shop(parcel),
                    "idle_days": idle_days(parcel),
                }
            )
        order = {"failed_attempt": 0, "out_for_delivery": 1, "in_transit": 2, "packed": 3, "pending": 4, "unknown": 5, "returned": 6, "delivered": 7}
        rows.sort(key=lambda r: (order.get(r["status"], 9), _neg_time(r["time"])))
        return rows


def _parse(value: str) -> datetime | None:
    """Parse an ISO time; naive values are taken as Home Assistant local time."""
    try:
        parsed = dt_util.parse_datetime(value) if value else None
    except ValueError:
        return None
    if parsed is not None and parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_util.get_default_time_zone())
    return parsed


def _neg_time(value: str) -> float:
    """Sort helper: newest first."""
    parsed = _parse(value)
    return -parsed.timestamp() if parsed else 0.0


def parcel_shop(parcel: dict[str, Any]) -> str:
    """Shop of a parcel: as given, else guessed from the courier (Cainiao = AliExpress, SPX = Shopee)."""
    return parcel.get("shop") or default_shop(parcel.get("carrier") or "")


def idle_days(parcel: dict[str, Any]) -> int:
    """Whole days since the parcel's last scan (or since it was added); 0 once it is delivered or returned."""
    track = parcel.get("track") or {}
    if track.get("status") in (STATUS_DELIVERED, STATUS_RETURNED):
        return 0
    last = _parse(track.get("time") or "") or _parse(parcel.get("added") or "")
    if not last:
        return 0
    return max(0, int((dt_util.utcnow() - last).total_seconds() // 86400))
