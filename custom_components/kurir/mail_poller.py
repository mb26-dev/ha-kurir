"""Poll the configured mailboxes for shop mails and feed them into the order book."""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .ai_names import async_translate, needs_ai, readable_names
from .const import (
    CONF_AI_TASK,
    CONF_MAILBOXES,
    DOMAIN,
    MAIL_MAX_PER_FOLDER,
    MAIL_POLL_SECONDS,
    MAIL_RUN_TIMEOUT,
    MAIL_SEARCH_DAYS,
)
from .imap_source import MailAuthError, MailboxConfig, MailboxFetcher, MailboxHealth
from .mailparse import parse_mail
from .notify_orders import EVENT_SOURCE_FAILED
from .orders import OrderUpdate, order_key

if TYPE_CHECKING:
    from .coordinator import KurirCoordinator

_LOGGER = logging.getLogger(__name__)


def mailbox_configs(options: dict[str, Any]) -> list[MailboxConfig]:
    """Mailboxes from the entry options."""
    boxes: list[MailboxConfig] = []
    for raw in options.get(CONF_MAILBOXES) or []:
        try:
            boxes.append(
                MailboxConfig(
                    id=str(raw["id"]),
                    host=str(raw["host"]),
                    port=int(raw.get("port") or 993),
                    user=str(raw["user"]),
                    password=str(raw["password"]),
                    folders=[str(f) for f in raw.get("folders") or ["INBOX"]],
                    done_label=str(raw.get("done_label") or "Kurir/Processed"),
                )
            )
        except (KeyError, TypeError, ValueError):
            _LOGGER.warning("Ignoring an incomplete mailbox entry in the Kurir options")
    return boxes


class MailPoller:
    """Runs one mailbox check after the other, never overlapping."""

    def __init__(self, hass: HomeAssistant, coordinator: KurirCoordinator, boxes: list[MailboxConfig]) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self.boxes = boxes
        self.health: dict[str, MailboxHealth] = {box.id: MailboxHealth() for box in boxes}
        self._lock = asyncio.Lock()
        self._unsub: Any = None
        self.auth_failed: set[str] = set()

    @callback
    def async_start(self) -> None:
        if not self.boxes:
            return
        self._unsub = async_track_time_interval(
            self.hass, self._async_tick, timedelta(seconds=MAIL_POLL_SECONDS), name="Kurir mail poll"
        )
        self.coordinator.config_entry.async_create_background_task(self.hass, self.async_run(), "kurir mail first run")

    @callback
    def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    async def _async_tick(self, _now: Any) -> None:
        await self.async_run()

    async def async_run(self) -> None:
        """Check every mailbox once. A run that is still busy makes the next tick skip."""
        if self._lock.locked() or self.coordinator.closed:
            return
        async with self._lock:
            for box in self.boxes:
                await self._async_run_box(box)
            self.coordinator.async_update_listeners()

    async def _async_run_box(self, box: MailboxConfig) -> None:
        health = self.health[box.id]
        try:
            processed = await asyncio.wait_for(self._async_process(box), MAIL_RUN_TIMEOUT)
        except MailAuthError as err:
            self._failure(box, "auth_failed", str(err))
            self.auth_failed.add(box.id)
            self.coordinator.config_entry.async_start_reauth(self.hass)
            return
        except TimeoutError:
            self._failure(box, "error", f"no answer within {MAIL_RUN_TIMEOUT} s")
            return
        except Exception as err:  # noqa: BLE001 - any failure of one mailbox must not stop the others
            self._failure(box, "error", str(err) or type(err).__name__)
            return
        now = dt_util.now()
        health.success(now.isoformat(), processed, now.date().isoformat())
        self.auth_failed.discard(box.id)
        ir.async_delete_issue(self.hass, DOMAIN, f"mail_{box.id}")

    def _failure(self, box: MailboxConfig, kind: str, message: str) -> None:
        _LOGGER.debug("Mailbox %s failed: %s", box.id, message)
        if self.health[box.id].failure(kind, message):
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                f"mail_{box.id}",
                is_fixable=False,
                severity=ir.IssueSeverity.ERROR,
                translation_key="mailbox_failing",
                translation_placeholders={"mailbox": box.user, "error": message[:200]},
            )
            self.hass.bus.async_fire(
                EVENT_SOURCE_FAILED, {"kind": "source_failed", "source": box.user, "error": message[:200]}
            )

    @property
    def _ai_entity(self) -> str:
        return self.coordinator.config_entry.options.get(CONF_AI_TASK) or ""

    def _wants_ai(self, update: OrderUpdate) -> bool:
        """Only when an AI entity is set, the names need it and the book has no names yet."""
        if not self._ai_entity or not needs_ai(update):
            return False
        book = self.coordinator.orders.orders
        return not all(
            (order := book.get(order_key(update.shop, number))) is not None and readable_names(order.items)
            for number in update.order_numbers
        )

    async def _async_process(self, box: MailboxConfig) -> int:
        """Fetch, apply, save, then mark. Returns the number of mails handled."""
        fetcher = MailboxFetcher(box)
        today = dt_util.now().date()
        rows = await self.hass.async_add_executor_job(
            fetcher.fetch_pending, MAIL_MAX_PER_FOLDER, MAIL_SEARCH_DAYS, today
        )
        if not rows:
            return 0
        handles: list[str] = []
        failed: Exception | None = None
        for handle, _raw, msg in rows:
            if self.coordinator.closed:
                # Unloaded meanwhile: the reloaded entry reads the rest.
                break
            try:
                update = parse_mail(msg)
                if update is not None and self._wants_ai(update):
                    update = await async_translate(self.hass, self._ai_entity, update, msg.text)
                if update is not None:
                    # Saved inside; a crash before marking only means the mail is read again,
                    # which the forward-only order book shrugs off.
                    await self.coordinator.async_apply_order_update(update)
            except Exception as err:  # noqa: BLE001 - this mail stays unmarked and is read again, the others go on
                _LOGGER.warning("Kurir could not use the mail \"%s\": %s", msg.subject[:80], err)
                failed = err
                continue
            if self.coordinator.closed:
                # Unloaded meanwhile: nothing was stored, the reloaded entry reads this mail again.
                break
            handles.append(handle)
        if handles:
            await self.hass.async_add_executor_job(fetcher.mark_done, handles)
        if failed is not None:
            raise failed
        return len(handles)
