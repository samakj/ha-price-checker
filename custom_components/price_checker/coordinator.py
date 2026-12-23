"""Keeps one item's price up to date.

Every item (config entry) has its own ``PriceCheckerCoordinator``. It:

* decides when the next check happens, adding random variation to the
  user's chosen interval each time;
* asks the shared ``Scraper`` for the product page (or, for retailers read
  through an API, the API's answer, using the saved keys) and the item's
  ``Retailer`` to read it;
* tracks the lowest price seen and when it was seen;
* saves its state to disk so nothing is lost across restarts, and so a
  restart does not cause an immediate burst of requests.

A failed check does not make the sensor unavailable. The last known price
stays in place and the error is shown in the ``last_error`` attribute.
"""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta
import logging
import random
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as date_time_utility

from .api_keys import get_saved_api_keys
from .const import (
    CONFIGURATION_ITEM_IDENTIFIER,
    CONFIGURATION_LOCALE,
    CONFIGURATION_RETAILER,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DEFAULT_UPDATE_INTERVAL_VARIATION_PERCENT,
    DOMAIN,
    NEW_ITEM_DELAY_MAXIMUM_SECONDS,
    NEW_ITEM_DELAY_MINIMUM_SECONDS,
    OPTION_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_VARIATION_PERCENT,
    STARTUP_DELAY_MAXIMUM_SECONDS,
    STARTUP_DELAY_MINIMUM_SECONDS,
    STORAGE_VERSION,
)
from .retailers import Currency, ItemCondition, LocaleCode, ProductInformation, Retailer, get_retailer
from .scraper import Scraper, ScraperError

_LOGGER = logging.getLogger(__name__)

type PriceCheckerConfigEntry = ConfigEntry[PriceCheckerCoordinator]


@dataclass(frozen=True)
class ItemData:
    """Everything known about an item. Saved to disk after every check."""

    price: float | None = None
    currency: str | None = None
    available: bool | None = None
    product_name: str | None = None
    image_url: str | None = None
    seller: str | None = None
    condition: ItemCondition | None = None
    delivery_cost: float | None = None
    target_price: float | None = None
    minimum_price: float | None = None
    minimum_price_date: datetime | None = None
    last_updated: datetime | None = None
    next_update: datetime | None = None
    last_error: str | None = None

    def to_storage(self) -> dict[str, Any]:
        """Return a JSON friendly dictionary for ``Store``."""
        stored = asdict(self)
        for key, value in stored.items():
            if isinstance(value, datetime):
                stored[key] = value.isoformat()
        return stored

    @classmethod
    def from_storage(cls, stored: dict[str, Any]) -> ItemData:
        """Rebuild from ``to_storage`` output, ignoring unknown keys."""
        known_fields = {name: stored.get(name) for name in cls.__dataclass_fields__}
        for key in ("minimum_price_date", "last_updated", "next_update"):
            stored_value = known_fields[key]
            if stored_value:
                known_fields[key] = date_time_utility.parse_datetime(stored_value)
        if known_fields["condition"]:
            known_fields["condition"] = ItemCondition(known_fields["condition"])
        return cls(**known_fields)


class PriceCheckerCoordinator(DataUpdateCoordinator[ItemData]):
    """Schedules and performs price checks for one item."""

    config_entry: PriceCheckerConfigEntry

    def __init__(
        self,
        home_assistant: HomeAssistant,
        config_entry: PriceCheckerConfigEntry,
        scraper: Scraper,
    ) -> None:
        """Set up the coordinator; call ``async_load`` before first use."""
        self.retailer: Retailer = get_retailer(config_entry.data[CONFIGURATION_RETAILER])
        self.locale_code: LocaleCode = LocaleCode(config_entry.data[CONFIGURATION_LOCALE])
        self.item_identifier: str = config_entry.data[CONFIGURATION_ITEM_IDENTIFIER]
        self.url: str = self.retailer.build_item_url(self.item_identifier, self.locale_code)
        self._scraper = scraper
        self._store: Store[dict[str, Any]] = Store(home_assistant, STORAGE_VERSION, f"{DOMAIN}.{config_entry.entry_id}")
        self._random = random.Random()
        self._check_lock = asyncio.Lock()
        super().__init__(
            home_assistant,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN} {config_entry.title}",
            # Replaced in ``async_load`` and after every check.
            update_interval=timedelta(seconds=STARTUP_DELAY_MAXIMUM_SECONDS),
        )

    # ------------------------------------------------------------------
    # Scheduling
    # ------------------------------------------------------------------

    @property
    def default_currency(self) -> Currency:
        """Currency of the item's locale, used until a page states one."""
        return self.retailer.get_locale(self.locale_code).currency

    @property
    def currency(self) -> str:
        """Currency of the latest known price."""
        return (self.data.currency if self.data else None) or self.default_currency

    def _choose_next_interval(self) -> timedelta:
        """Pick the time until the next check: the user's interval +/- variation."""
        options = self.config_entry.options
        interval_minutes = options.get(OPTION_UPDATE_INTERVAL_MINUTES, DEFAULT_UPDATE_INTERVAL_MINUTES)
        variation_percent = options.get(
            OPTION_UPDATE_INTERVAL_VARIATION_PERCENT, DEFAULT_UPDATE_INTERVAL_VARIATION_PERCENT
        )
        variation_fraction = variation_percent / 100
        factor = self._random.uniform(1 - variation_fraction, 1 + variation_fraction)
        return timedelta(minutes=interval_minutes * factor)

    async def async_load(self) -> None:
        """Restore saved state and choose when the first check happens.

        If a check was already planned before the restart and is still in the
        future, that plan is kept. Otherwise the first check is delayed by a
        random amount so that a restart does not check every item at once.
        A newly added item is checked after a short random delay instead.
        """
        stored = await self._store.async_load()
        data = ItemData.from_storage(stored) if stored else ItemData(currency=self.default_currency)

        now = date_time_utility.utcnow()
        if stored is None:
            # A newly added item: check it soon so the user sees a price.
            startup_delay = timedelta(
                seconds=self._random.uniform(NEW_ITEM_DELAY_MINIMUM_SECONDS, NEW_ITEM_DELAY_MAXIMUM_SECONDS)
            )
        else:
            startup_delay = timedelta(
                seconds=self._random.uniform(STARTUP_DELAY_MINIMUM_SECONDS, STARTUP_DELAY_MAXIMUM_SECONDS)
            )
        planned_delay = data.next_update - now if data.next_update else timedelta(0)
        # If the interval was shortened, do not keep waiting for a check that
        # was planned with the old, longer interval.
        planned_delay = min(planned_delay, self._choose_next_interval())
        delay = max(planned_delay, startup_delay)

        # The coordinator schedules its next check ``update_interval`` after
        # the previous one (or after the first entity subscribes).
        self.update_interval = delay
        self.data = replace(data, next_update=now + delay)
        self.last_update_success = True

    # ------------------------------------------------------------------
    # Target price
    # ------------------------------------------------------------------

    async def async_set_target_price(self, target_price: float | None) -> None:
        """Save the price the user is waiting for; ``None`` removes it."""
        self.data = replace(self.data, target_price=target_price)
        # Not ``async_set_updated_data``, which would postpone the next check.
        self.async_update_listeners()
        await self._store.async_save(self.data.to_storage())

    # ------------------------------------------------------------------
    # Checking the price
    # ------------------------------------------------------------------

    async def async_force_refresh(self) -> None:
        """Check the price now, unless a check for this item is already running.

        The request still waits its turn on the site, so forcing several
        items at once does not send a burst of requests.
        """
        if self._check_lock.locked():
            _LOGGER.debug("A check of %s is already running; not starting another", self.url)
            return
        await self.async_refresh()

    async def _async_update_data(self) -> ItemData:
        """Fetch and parse the product page and update the stored data.

        Called by Home Assistant on the schedule set by ``update_interval`` and
        by ``async_force_refresh``.
        """
        async with self._check_lock:
            next_interval = self._choose_next_interval()
            self.update_interval = next_interval
            now = date_time_utility.utcnow()

            # Read the keys at every check, so changed keys are used straight away.
            api_keys = get_saved_api_keys(self.hass, self.retailer.name) if self.retailer.requires_api_keys else None
            try:
                product_page = await self._scraper.async_fetch_and_parse_product_page(
                    self.retailer, self.locale_code, self.url, api_keys=api_keys
                )
            except ScraperError as error:
                _LOGGER.warning("Could not check the price of %s: %s", self.url, error)
                self.data = replace(
                    self.data,
                    next_update=date_time_utility.utcnow() + next_interval,
                    last_error=str(error),
                )
            else:
                updated = self._merge(self.data, product_page.information, now)
                self.data = replace(updated, next_update=date_time_utility.utcnow() + next_interval)

            # The user can change the target price while the page loads or
            # while this saves. Reading and replacing ``self.data`` only when
            # needed, with no wait in between, keeps that change.
            await self._store.async_save(self.data.to_storage())
            return self.data

    def _merge(self, previous: ItemData, information: ProductInformation, now: datetime) -> ItemData:
        """Combine a fresh page reading with what was known before.

        When the page shows no price (usually out of stock), the previous
        price is kept so the history graph has no gaps; ``available`` tells
        the two cases apart. The seller, condition and delivery cost belong
        to a price, so they are kept or replaced together with it.
        """
        keep_previous_offer = information.price is None and previous.price is not None
        offer = previous if keep_previous_offer else information
        price = information.price if information.price is not None else previous.price
        minimum_price = previous.minimum_price
        minimum_price_date = previous.minimum_price_date
        if information.price is not None and (minimum_price is None or information.price < minimum_price):
            minimum_price = information.price
            minimum_price_date = now

        return ItemData(
            price=price,
            currency=information.currency or previous.currency or self.default_currency,
            available=information.available,
            product_name=information.product_name or previous.product_name,
            image_url=information.image_url or previous.image_url,
            seller=offer.seller,
            condition=offer.condition,
            delivery_cost=offer.delivery_cost,
            target_price=previous.target_price,
            minimum_price=minimum_price,
            minimum_price_date=minimum_price_date,
            last_updated=now,
            last_error=None,
        )
