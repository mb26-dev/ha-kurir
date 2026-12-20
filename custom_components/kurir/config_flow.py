"""Config and options flow for Kurir."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_AI_TASK,
    CONF_COUNTRY,
    CONF_ETRACKINGS_KEY,
    CONF_ETRACKINGS_MONTHLY_LIMIT,
    CONF_ETRACKINGS_RESET_DAY,
    CONF_ETRACKINGS_SECRET,
    CONF_KEEP_DELIVERED_DAYS,
    CONF_MAILBOXES,
    CONF_NOTIFY_EVENTS,
    CONF_NOTIFY_TARGETS,
    CONF_SCAN_INTERVAL,
    CONF_STUCK_DAYS,
    COUNTRIES,
    DEFAULT_ETRACKINGS_MONTHLY_LIMIT,
    DEFAULT_ETRACKINGS_RESET_DAY,
    DEFAULT_KEEP_DELIVERED_DAYS,
    DEFAULT_NOTIFY_EVENTS,
    DEFAULT_SCAN_INTERVAL_MIN,
    DOMAIN,
    MAIL_SEARCH_DAYS,
    MIN_SCAN_INTERVAL_MIN,
    NAME,
    NOTIFY_EVENTS,
    ORDER_SHOPS,
    STUCK_DAYS,
)
from .imap_source import MailAuthError, MailboxConfig, MailboxFetcher
from .mailbox_options import GMAIL_HOST, folder_choices, folder_label, mailbox_id, remove_mailbox, upsert_mailbox

COUNTRY_SELECTOR = SelectSelector(
    SelectSelectorConfig(
        options=[SelectOptionDict(value=code, label=label) for code, label in COUNTRIES.items()],
        mode=SelectSelectorMode.DROPDOWN,
    )
)
SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
EMAIL = TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL))
PORT = NumberSelector(NumberSelectorConfig(min=1, max=65535, step=1, mode=NumberSelectorMode.BOX))
DAYS = NumberSelector(NumberSelectorConfig(min=1, max=60, step=1, unit_of_measurement="d", mode=NumberSelectorMode.BOX))
BOOTSTRAP = SelectSelector(
    SelectSelectorConfig(options=["last_30_days", "new_only"], translation_key="bootstrap", mode=SelectSelectorMode.LIST)
)
ADD_NEW = "__add__"


def _country_default(hass_country: str | None) -> str:
    code = (hass_country or "").lower()
    return code if code in COUNTRIES else "th"


def _test_mailbox(box: MailboxConfig) -> list[str]:
    """Runs in the executor: log in and list the folders."""
    return MailboxFetcher(box).list_folders()


def _mark_existing(box: MailboxConfig) -> int:
    """Runs in the executor: mark the mails already in the folders, so only new ones are read."""
    return MailboxFetcher(box).mark_all_done(MAIL_SEARCH_DAYS)


async def _async_check(hass: HomeAssistant, box: MailboxConfig) -> tuple[list[str], str | None]:
    try:
        folders = await hass.async_add_executor_job(_test_mailbox, box)
    except MailAuthError:
        return [], "invalid_auth"
    except Exception:  # noqa: BLE001 - any other failure means the server could not be used
        return [], "cannot_connect"
    return folders, None


def _box_config(raw: dict[str, Any]) -> MailboxConfig:
    return MailboxConfig(
        id=raw.get("id") or mailbox_id(raw["user"], raw["host"]),
        host=raw["host"],
        port=int(raw.get("port") or 993),
        user=raw["user"],
        password=raw["password"],
        folders=list(raw.get("folders") or []),
    )


class _MailboxSteps:
    """Add or edit one mailbox: server + login, folders, first-run choice. Shared by both flows."""

    hass: HomeAssistant
    _boxes: list[dict[str, Any]]
    _pending: dict[str, Any]
    _folders: list[str]

    async def _async_mailbox_saved(self) -> ConfigFlowResult:  # pragma: no cover - overridden
        raise NotImplementedError

    async def async_step_mailbox(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current = getattr(self, "_pending", None) or {}
        if user_input is not None:
            raw = {
                "id": current.get("id") or "",
                "host": user_input["host"].strip(),
                "port": int(user_input["port"]),
                "user": user_input["user"].strip(),
                "password": user_input.get("password") or current.get("password") or "",
                "folders": current.get("folders") or [],
            }
            folders, error = await _async_check(self.hass, _box_config(raw))
            if error:
                errors["base"] = error
            else:
                self._pending, self._folders = raw, folder_choices(folders)
                return await self.async_step_folders()
        schema = vol.Schema(
            {
                vol.Required("host", default=current.get("host", GMAIL_HOST)): str,
                vol.Required("port", default=current.get("port", 993)): PORT,
                vol.Required("user", default=current.get("user", "")): EMAIL,
                vol.Optional("password", default=""): SECRET,
            }
        )
        return self.async_show_form(step_id="mailbox", data_schema=schema, errors=errors)  # type: ignore[attr-defined]

    async def async_step_folders(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = [f for f in user_input.get("folders") or [] if f in self._folders]
            if not chosen:
                errors["base"] = "no_folder"
            else:
                self._pending["folders"] = chosen
                if self._pending.get("id"):
                    return await self._async_finish_box()
                return await self.async_step_bootstrap()
        selected = [f for f in self._pending.get("folders") or [] if f in self._folders]
        schema = vol.Schema(
            {
                vol.Required("folders", default=selected): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=f, label=folder_label(f)) for f in self._folders],
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
        return self.async_show_form(  # type: ignore[attr-defined]
            step_id="folders",
            data_schema=schema,
            errors=errors,
            description_placeholders={"mailbox": self._pending["user"]},
        )

    async def async_step_bootstrap(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            if user_input["bootstrap"] == "new_only":
                try:
                    await self.hass.async_add_executor_job(_mark_existing, _box_config(self._pending))
                except Exception:  # noqa: BLE001
                    return self.async_show_form(  # type: ignore[attr-defined]
                        step_id="bootstrap",
                        data_schema=vol.Schema({vol.Required("bootstrap", default="new_only"): BOOTSTRAP}),
                        errors={"base": "cannot_connect"},
                    )
            return await self._async_finish_box()
        schema = vol.Schema({vol.Required("bootstrap", default="last_30_days"): BOOTSTRAP})
        return self.async_show_form(step_id="bootstrap", data_schema=schema)  # type: ignore[attr-defined]

    async def _async_finish_box(self) -> ConfigFlowResult:
        self._boxes = upsert_mailbox(self._boxes, self._pending)
        self._pending, self._folders = {}, []
        return await self._async_mailbox_saved()


class KurirConfigFlow(_MailboxSteps, ConfigFlow, domain=DOMAIN):
    """Set up Kurir."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._boxes: list[dict[str, Any]] = []
        self._pending: dict[str, Any] = {}
        self._folders: list[str] = []
        self._reauth_id = ""

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")
        errors: dict[str, str] = {}
        if user_input is not None:
            key = (user_input.get(CONF_ETRACKINGS_KEY) or "").strip()
            secret = (user_input.get(CONF_ETRACKINGS_SECRET) or "").strip()
            if bool(key) != bool(secret):
                errors["base"] = "etrackings_incomplete"
            else:
                self._data = {
                    CONF_COUNTRY: user_input[CONF_COUNTRY],
                    CONF_ETRACKINGS_KEY: key,
                    CONF_ETRACKINGS_SECRET: secret,
                }
                return await self.async_step_mail_choice()
        schema = vol.Schema(
            {
                vol.Required(CONF_COUNTRY, default=_country_default(self.hass.config.country)): COUNTRY_SELECTOR,
                vol.Optional(CONF_ETRACKINGS_KEY, default=""): SECRET,
                vol.Optional(CONF_ETRACKINGS_SECRET, default=""): SECRET,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_mail_choice(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="mail_choice",
            menu_options=["mailbox", "finish"],
            description_placeholders={"count": str(len(self._boxes))},
        )

    async def _async_mailbox_saved(self) -> ConfigFlowResult:
        return await self.async_step_mail_choice()

    async def async_step_finish(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_create_entry(title=NAME, data=self._data, options={CONF_MAILBOXES: self._boxes})

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = (user_input.get(CONF_ETRACKINGS_KEY) or "").strip()
            secret = (user_input.get(CONF_ETRACKINGS_SECRET) or "").strip()
            if bool(key) != bool(secret):
                errors["base"] = "etrackings_incomplete"
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    data={CONF_COUNTRY: user_input[CONF_COUNTRY], CONF_ETRACKINGS_KEY: key, CONF_ETRACKINGS_SECRET: secret},
                )
        schema = vol.Schema(
            {
                vol.Required(CONF_COUNTRY, default=entry.data.get(CONF_COUNTRY, "th")): COUNTRY_SELECTOR,
                vol.Optional(CONF_ETRACKINGS_KEY, default=entry.data.get(CONF_ETRACKINGS_KEY, "")): SECRET,
                vol.Optional(CONF_ETRACKINGS_SECRET, default=entry.data.get(CONF_ETRACKINGS_SECRET, "")): SECRET,
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        boxes: list[dict[str, Any]] = list(entry.options.get(CONF_MAILBOXES) or [])
        if not boxes:
            return self.async_abort(reason="reauth_successful")
        poller = getattr(getattr(entry, "runtime_data", None), "mail_poller", None)
        failed = sorted(getattr(poller, "auth_failed", set()) or [])
        default = failed[0] if failed else boxes[0]["id"]
        errors: dict[str, str] = {}
        if user_input is not None:
            raw = next((b for b in boxes if b["id"] == user_input["mailbox"]), None)
            if raw is None:
                errors["base"] = "cannot_connect"
            else:
                raw = dict(raw, password=user_input["password"])
                _folders, error = await _async_check(self.hass, _box_config(raw))
                if error:
                    errors["base"] = error
                else:
                    options = dict(entry.options, **{CONF_MAILBOXES: upsert_mailbox(boxes, raw)})
                    self.hass.config_entries.async_update_entry(entry, options=options)
                    await self.hass.config_entries.async_reload(entry.entry_id)
                    return self.async_abort(reason="reauth_successful")
        schema = vol.Schema(
            {
                vol.Required("mailbox", default=default): SelectSelector(
                    SelectSelectorConfig(
                        options=[SelectOptionDict(value=b["id"], label=b["user"]) for b in boxes],
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required("password"): SECRET,
            }
        )
        return self.async_show_form(step_id="reauth_confirm", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return KurirOptionsFlow()


class KurirOptionsFlow(_MailboxSteps, OptionsFlow):
    """General settings, shop mailboxes, notifications and AI item names."""

    def __init__(self) -> None:
        self._boxes: list[dict[str, Any]] = []
        self._pending: dict[str, Any] = {}
        self._folders: list[str] = []

    def _save(self, **changes: Any) -> ConfigFlowResult:
        return self.async_create_entry(data=dict(self.config_entry.options, **changes))

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._boxes = [dict(b) for b in self.config_entry.options.get(CONF_MAILBOXES) or []]
        return self.async_show_menu(step_id="init", menu_options=["general", "mailboxes", "notifications", "ai"])

    async def async_step_general(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        opts = self.config_entry.options
        data = self.config_entry.data
        stuck = dict(STUCK_DAYS, **(opts.get(CONF_STUCK_DAYS) or {}))
        if user_input is not None:
            key = (user_input.get(CONF_ETRACKINGS_KEY) or "").strip()
            secret = (user_input.get(CONF_ETRACKINGS_SECRET) or "").strip()
            if bool(key) != bool(secret):
                errors["base"] = "etrackings_incomplete"
            else:
                return self._save(
                    **{
                        CONF_ETRACKINGS_KEY: key,
                        CONF_ETRACKINGS_SECRET: secret,
                        CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                        CONF_KEEP_DELIVERED_DAYS: int(user_input[CONF_KEEP_DELIVERED_DAYS]),
                        CONF_ETRACKINGS_MONTHLY_LIMIT: int(user_input[CONF_ETRACKINGS_MONTHLY_LIMIT]),
                        CONF_ETRACKINGS_RESET_DAY: int(user_input[CONF_ETRACKINGS_RESET_DAY]),
                        CONF_STUCK_DAYS: {shop: int(user_input[f"stuck_{shop}"]) for shop in ORDER_SHOPS},
                    }
                )
        fields: dict[Any, Any] = {
            vol.Optional(
                CONF_ETRACKINGS_KEY, default=opts.get(CONF_ETRACKINGS_KEY, data.get(CONF_ETRACKINGS_KEY, ""))
            ): SECRET,
            vol.Optional(
                CONF_ETRACKINGS_SECRET, default=opts.get(CONF_ETRACKINGS_SECRET, data.get(CONF_ETRACKINGS_SECRET, ""))
            ): SECRET,
            vol.Required(CONF_SCAN_INTERVAL, default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL_MIN)): NumberSelector(
                NumberSelectorConfig(min=MIN_SCAN_INTERVAL_MIN, max=360, step=5, unit_of_measurement="min", mode=NumberSelectorMode.BOX)
            ),
            vol.Required(
                CONF_KEEP_DELIVERED_DAYS, default=opts.get(CONF_KEEP_DELIVERED_DAYS, DEFAULT_KEEP_DELIVERED_DAYS)
            ): NumberSelector(NumberSelectorConfig(min=0, max=30, step=1, unit_of_measurement="d", mode=NumberSelectorMode.BOX)),
            vol.Required(
                CONF_ETRACKINGS_MONTHLY_LIMIT, default=opts.get(CONF_ETRACKINGS_MONTHLY_LIMIT, DEFAULT_ETRACKINGS_MONTHLY_LIMIT)
            ): NumberSelector(NumberSelectorConfig(min=0, max=10000, step=1, mode=NumberSelectorMode.BOX)),
            vol.Required(
                CONF_ETRACKINGS_RESET_DAY, default=opts.get(CONF_ETRACKINGS_RESET_DAY, DEFAULT_ETRACKINGS_RESET_DAY)
            ): NumberSelector(NumberSelectorConfig(min=1, max=31, step=1, mode=NumberSelectorMode.BOX)),
        }
        for shop in ORDER_SHOPS:
            fields[vol.Required(f"stuck_{shop}", default=stuck[shop])] = DAYS
        return self.async_show_form(step_id="general", data_schema=vol.Schema(fields), errors=errors)

    async def async_step_mailboxes(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            choice = user_input["mailbox"]
            if choice == ADD_NEW:
                self._pending = {}
                return await self.async_step_mailbox()
            if user_input.get("remove"):
                return self._save(**{CONF_MAILBOXES: remove_mailbox(self._boxes, choice)})
            self._pending = dict(next(b for b in self._boxes if b["id"] == choice))
            return await self.async_step_mailbox()
        options = [SelectOptionDict(value=b["id"], label=b["user"]) for b in self._boxes]
        options.append(SelectOptionDict(value=ADD_NEW, label="+"))
        schema = vol.Schema(
            {
                vol.Required("mailbox", default=self._boxes[0]["id"] if self._boxes else ADD_NEW): SelectSelector(
                    SelectSelectorConfig(options=options, mode=SelectSelectorMode.LIST)
                ),
                vol.Optional("remove", default=False): bool,
            }
        )
        return self.async_show_form(step_id="mailboxes", data_schema=schema)

    async def _async_mailbox_saved(self) -> ConfigFlowResult:
        return self._save(**{CONF_MAILBOXES: self._boxes})

    async def async_step_notifications(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        opts = self.config_entry.options
        if user_input is not None:
            return self._save(
                **{
                    CONF_NOTIFY_TARGETS: list(user_input.get(CONF_NOTIFY_TARGETS) or []),
                    CONF_NOTIFY_EVENTS: [e for e in user_input.get(CONF_NOTIFY_EVENTS) or [] if e in NOTIFY_EVENTS],
                }
            )
        services = sorted(f"notify.{name}" for name in self.hass.services.async_services_for_domain("notify"))
        schema = vol.Schema(
            {
                vol.Optional(CONF_NOTIFY_TARGETS, default=list(opts.get(CONF_NOTIFY_TARGETS) or [])): SelectSelector(
                    SelectSelectorConfig(options=services, multiple=True, custom_value=True, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Optional(
                    CONF_NOTIFY_EVENTS, default=list(opts.get(CONF_NOTIFY_EVENTS) or DEFAULT_NOTIFY_EVENTS)
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=list(NOTIFY_EVENTS), multiple=True, translation_key="notify_events", mode=SelectSelectorMode.LIST
                    )
                ),
            }
        )
        return self.async_show_form(step_id="notifications", data_schema=schema)

    async def async_step_ai(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = self.config_entry.options.get(CONF_AI_TASK) or ""
        if user_input is not None:
            return self._save(**{CONF_AI_TASK: user_input.get(CONF_AI_TASK) or ""})
        key = vol.Optional(CONF_AI_TASK, description={"suggested_value": current} if current else None)
        schema = vol.Schema({key: EntitySelector(EntitySelectorConfig(domain="ai_task"))})
        return self.async_show_form(step_id="ai", data_schema=schema)
