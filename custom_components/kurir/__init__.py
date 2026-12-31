"""Kurir - last-mile parcel tracking for Southeast Asia."""

from __future__ import annotations

import logging
from pathlib import Path

import voluptuous as vol
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from .carriers import find_tracking_numbers
from .const import (
    ATTR_CARRIER,
    ATTR_EVENTS,
    ATTR_NAME,
    ATTR_SHOP,
    ATTR_SOURCE,
    ATTR_STATUS,
    ATTR_TEXT,
    ATTR_TRACKING_NUMBER,
    ATTR_USED,
    CARD_URL,
    DOMAIN,
    ICONS_URL,
    SERVICE_ADD_FROM_TEXT,
    SERVICE_ADD_PARCEL,
    SERVICE_IMPORT_EVENTS,
    SERVICE_REFRESH,
    SERVICE_REMOVE_PARCEL,
    SERVICE_SET_ETRACKINGS_USAGE,
    SHOPS,
    STATUSES,
    VERSION,
)
from .companion_link import CompanionLink
from .coordinator import KurirCoordinator
from .orders import updates_from_import
from .mail_poller import MailPoller, mailbox_configs
from .notify_orders import async_setup as async_setup_notifications

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type KurirConfigEntry = ConfigEntry[KurirCoordinator]

ADD_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TRACKING_NUMBER): cv.string,
        vol.Optional(ATTR_NAME, default=""): cv.string,
        vol.Optional(ATTR_CARRIER): cv.string,
        vol.Optional(ATTR_SHOP, default=""): vol.Any("", vol.In(SHOPS)),
    }
)
ADD_TEXT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TEXT): cv.string,
        vol.Optional(ATTR_NAME, default=""): cv.string,
        vol.Optional(ATTR_SHOP, default=""): vol.Any("", vol.In(SHOPS)),
    }
)
REMOVE_SCHEMA = vol.Schema({vol.Required(ATTR_TRACKING_NUMBER): cv.string})
EVENT_SCHEMA = vol.Schema(
    {
        vol.Required("event"): cv.string,
        vol.Optional("time", default=""): cv.string,
        vol.Optional("location", default=""): cv.string,
    },
    extra=vol.REMOVE_EXTRA,
)
IMPORT_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_TRACKING_NUMBER): cv.string,
        vol.Required(ATTR_EVENTS): vol.All(cv.ensure_list, [EVENT_SCHEMA]),
        vol.Optional(ATTR_CARRIER): cv.string,
        vol.Optional(ATTR_NAME, default=""): cv.string,
        vol.Optional(ATTR_STATUS, default=""): vol.Any("", vol.In(STATUSES)),
        vol.Optional(ATTR_SOURCE, default="Kurir Companion"): cv.string,
        vol.Optional(ATTR_SHOP, default=""): vol.Any("", vol.In(SHOPS)),
    }
)
REMOVE_ORDER_SCHEMA = vol.Schema({vol.Required("shop"): vol.In(["lazada", "shopee", "aliexpress"]), vol.Required("order_number"): cv.string})
IMPORT_ORDERS_SCHEMA = vol.Schema({vol.Required("orders"): vol.All(cv.ensure_list, [dict])})
USAGE_SCHEMA = vol.Schema({vol.Required(ATTR_USED): vol.All(vol.Coerce(int), vol.Range(min=0, max=100000))})


def _coordinator(hass: HomeAssistant) -> KurirCoordinator:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    raise HomeAssistantError("Kurir is not set up")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the card and the services."""
    card = Path(__file__).parent / "frontend" / "kurir-card.js"
    icons = Path(__file__).parent / "frontend" / "icons"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(card), True), StaticPathConfig(ICONS_URL, str(icons), True)]
    )
    add_extra_js_url(hass, f"{CARD_URL}?v={VERSION}")

    async def add_parcel(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass)
        try:
            added = await coord.async_add_parcel(
                call.data[ATTR_TRACKING_NUMBER],
                call.data.get(ATTR_NAME, ""),
                call.data.get(ATTR_CARRIER),
                call.data.get(ATTR_SHOP, ""),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err
        return {"added": added}

    async def add_from_text(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass)
        found = find_tracking_numbers(call.data[ATTR_TEXT])
        added: list[str] = []
        for tn, carrier in found:
            if await coord.async_add_parcel(tn, call.data.get(ATTR_NAME, ""), carrier, call.data.get(ATTR_SHOP, "")):
                added.append(tn)
        return {"found": [tn for tn, _ in found], "added": added}

    async def remove_parcel(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass)
        removed = await coord.async_remove_parcel(call.data[ATTR_TRACKING_NUMBER])
        return {"removed": removed}

    async def import_events(call: ServiceCall) -> ServiceResponse:
        coord = _coordinator(hass)
        try:
            return await coord.async_import_events(
                call.data[ATTR_TRACKING_NUMBER],
                call.data[ATTR_EVENTS],
                call.data.get(ATTR_CARRIER),
                call.data.get(ATTR_NAME, ""),
                call.data.get(ATTR_STATUS, ""),
                call.data.get(ATTR_SOURCE, "Kurir Companion"),
                call.data.get(ATTR_SHOP, ""),
            )
        except ValueError as err:
            raise ServiceValidationError(str(err)) from err

    async def refresh(call: ServiceCall) -> None:
        await _coordinator(hass).async_refresh()

    async def set_etrackings_usage(call: ServiceCall) -> None:
        await _coordinator(hass).async_set_etrackings_usage(call.data[ATTR_USED])

    hass.services.async_register(
        DOMAIN, SERVICE_ADD_PARCEL, add_parcel, schema=ADD_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        DOMAIN, SERVICE_ADD_FROM_TEXT, add_from_text, schema=ADD_TEXT_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        DOMAIN, SERVICE_REMOVE_PARCEL, remove_parcel, schema=REMOVE_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        DOMAIN, SERVICE_IMPORT_EVENTS, import_events, schema=IMPORT_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(DOMAIN, SERVICE_REFRESH, refresh)

    async def import_orders(call: ServiceCall) -> ServiceResponse:
        """One-off import of orders from another tracker (by order number only)."""
        coordinator = _coordinator(hass)
        now = dt_util.now().replace(microsecond=0).isoformat()
        updates = updates_from_import(dict(call.data), now)
        for update in updates:
            await coordinator.async_apply_order_update(update)
        return {"imported": len(updates)}

    hass.services.async_register(
        DOMAIN, "import_orders", import_orders, schema=IMPORT_ORDERS_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    async def remove_order(call: ServiceCall) -> None:
        """Forget a wrong order."""
        if not await _coordinator(hass).async_remove_order(call.data["shop"], call.data["order_number"]):
            raise HomeAssistantError(f"Kurir knows no {call.data['shop']} order {call.data['order_number']}")

    hass.services.async_register(DOMAIN, "remove_order", remove_order, schema=REMOVE_ORDER_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_SET_ETRACKINGS_USAGE, set_etrackings_usage, schema=USAGE_SCHEMA)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: KurirConfigEntry) -> bool:
    """Set up Kurir from a config entry."""
    coordinator = KurirCoordinator(hass, entry)
    await coordinator.async_load()
    entry.async_on_unload(coordinator.async_close)
    # Before the first refresh: news it finds must reach the listeners.
    await async_setup_notifications(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    coordinator.mail_poller = MailPoller(hass, coordinator, mailbox_configs(dict(entry.options)))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator.mail_poller.async_start()
    entry.async_on_unload(coordinator.mail_poller.async_stop)
    entry.async_on_unload(coordinator.async_start_fast_poll())
    coordinator.companion = CompanionLink(hass, coordinator)
    for unsub in coordinator.companion.async_start():
        entry.async_on_unload(unsub)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    entry.async_create_background_task(hass, coordinator.async_name_items(), "kurir_name_items")
    return True


async def _async_reload(hass: HomeAssistant, entry: KurirConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: KurirConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: KurirConfigEntry) -> None:
    """Delete stored parcels when the entry is removed."""
    coordinator = KurirCoordinator(hass, entry)
    await coordinator.async_remove_store()
