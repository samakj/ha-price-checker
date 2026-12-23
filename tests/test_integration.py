"""End to end tests of the integration inside Home Assistant.

The scraper is replaced by a fake that returns prepared HTML, so no network
traffic happens.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.price_checker.const import (
    CONFIGURATION_ITEM_IDENTIFIER,
    CONFIGURATION_LOCALE,
    CONFIGURATION_RETAILER,
    DOMAIN,
    OPTION_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_VARIATION_PERCENT,
)
from custom_components.price_checker.scraper import SiteBlockedError

SENSOR = "sensor.kettle"
BUTTON = "button.kettle_refresh_price"
TARGET_PRICE = "number.kettle_target_price"
BELOW_TARGET = "binary_sensor.kettle_below_target"


def amazon_page(price: str | None) -> str:
    """Return a minimal Amazon product page with the given price."""
    price_html = (
        f'<div id="corePrice_feature_div"><span class="a-price"><span class="a-offscreen">{price}</span></span></div>'
        '<input id="add-to-cart-button">'
        if price
        else ""
    )
    return f'<html><span id="productTitle">Example Kettle</span>{price_html}</html>'


@pytest.fixture
def fetch_page():
    """Replace the network fetch with a mock the test controls."""
    with patch("custom_components.price_checker.scraper.Scraper.async_fetch_page", new_callable=AsyncMock) as mock:
        mock.return_value = amazon_page("49,99 €")
        yield mock


@pytest.fixture
def config_entry(hass: HomeAssistant) -> MockConfigEntry:
    """An Amazon Germany item checked every 60 minutes with no variation."""
    mock_config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Kettle",
        unique_id="amazon_de_B0ABCDEFGH",
        data={
            CONFIGURATION_RETAILER: "amazon",
            CONFIGURATION_LOCALE: "de",
            CONFIGURATION_ITEM_IDENTIFIER: "B0ABCDEFGH",
        },
        options={OPTION_UPDATE_INTERVAL_MINUTES: 60, OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: 0},
    )
    mock_config_entry.add_to_hass(hass)
    return mock_config_entry


async def _set_up(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)


def _sensor_state(hass: HomeAssistant) -> State:
    """Return the price sensor's state, which every test expects to exist."""
    state = hass.states.get(SENSOR)
    assert state is not None
    return state


async def _advance(hass: HomeAssistant, freezer: FrozenDateTimeFactory, delta: timedelta) -> None:
    freezer.tick(delta)
    async_fire_time_changed(hass)
    await hass.async_block_till_done(wait_background_tasks=True)


# ----------------------------------------------------------------------
# Config flow
# ----------------------------------------------------------------------


async def test_add_item_from_url(hass: HomeAssistant) -> None:
    """Pasting a product address creates an item with default options."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "from_url"})

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"url": "https://www.example.com/thing"})
    assert result["errors"] == {"url": "unsupported_url"}

    with patch("custom_components.price_checker.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"url": "https://www.amazon.de/Kettle/dp/B0ABCDEFGH?ref=x", "name": "Kettle"},
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kettle"
    assert result["data"] == {
        CONFIGURATION_RETAILER: "amazon",
        CONFIGURATION_LOCALE: "de",
        CONFIGURATION_ITEM_IDENTIFIER: "B0ABCDEFGH",
    }
    assert result["options"][OPTION_UPDATE_INTERVAL_MINUTES] == 360


async def test_add_item_manually(hass: HomeAssistant) -> None:
    """Choosing retailer, locale and identifier creates an item."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "manual_retailer"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"retailer": "amazon"})
    assert result["step_id"] == "manual_item"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"locale": "uk", "item_identifier": "too short"}
    )
    assert result["errors"] == {"item_identifier": "invalid_item_identifier"}

    with patch("custom_components.price_checker.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"locale": "uk", "item_identifier": "b0abcdefgh"}
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Amazon uk B0ABCDEFGH"
    assert result["data"][CONFIGURATION_ITEM_IDENTIFIER] == "B0ABCDEFGH"


async def test_same_item_cannot_be_added_twice(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Adding an item that is already watched is refused."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "from_url"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"url": "https://www.amazon.de/dp/B0ABCDEFGH"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow(hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page) -> None:
    """The interval and variation can be changed later."""
    await _set_up(hass, config_entry)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {OPTION_UPDATE_INTERVAL_MINUTES: 120, OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: 10},
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert config_entry.options == {
        OPTION_UPDATE_INTERVAL_MINUTES: 120,
        OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: 10,
    }
    assert config_entry.state is ConfigEntryState.LOADED


# ----------------------------------------------------------------------
# Sensor and scheduling
# ----------------------------------------------------------------------


async def test_price_is_checked_on_schedule(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory
) -> None:
    """The first check is delayed, later checks follow the interval."""
    await _set_up(hass, config_entry)

    state = _sensor_state(hass)
    assert state.state == "unknown"
    assert state.attributes["retailer"] == "Amazon"
    assert state.attributes["retailer_locale"] == "de"
    assert state.attributes["unit_of_measurement"] == "EUR"
    assert state.attributes["next_update"] is not None
    fetch_page.assert_not_awaited()

    # A new item is first checked within 30 seconds.
    await _advance(hass, freezer, timedelta(seconds=31))
    fetch_page.assert_awaited_once()
    state = _sensor_state(hass)
    assert state.state == "49.99"
    assert state.attributes["minimum_price"] == 49.99
    assert state.attributes["available"] is True
    assert state.attributes["product_name"] == "Example Kettle"
    assert state.attributes["url"] == "https://www.amazon.de/dp/B0ABCDEFGH"
    first_minimum_date = state.attributes["minimum_price_date"]
    assert state.attributes["last_updated"] == first_minimum_date

    # The price rises: the minimum stays.
    fetch_page.return_value = amazon_page("59,99 €")
    await _advance(hass, freezer, timedelta(minutes=61))
    assert fetch_page.await_count == 2
    state = _sensor_state(hass)
    assert state.state == "59.99"
    assert state.attributes["minimum_price"] == 49.99
    assert state.attributes["minimum_price_date"] == first_minimum_date

    # The price falls below the minimum: a new minimum is recorded.
    fetch_page.return_value = amazon_page("39,99 €")
    await _advance(hass, freezer, timedelta(minutes=61))
    state = _sensor_state(hass)
    assert state.attributes["minimum_price"] == 39.99
    assert state.attributes["minimum_price_date"] > first_minimum_date

    # Out of stock with no price: last price kept, marked unavailable.
    fetch_page.return_value = amazon_page(None)
    await _advance(hass, freezer, timedelta(minutes=61))
    state = _sensor_state(hass)
    assert state.state == "39.99"
    assert state.attributes["available"] is False


async def test_failed_check_keeps_last_price(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory
) -> None:
    """A blocked request is reported in ``last_error`` without losing the price."""
    await _set_up(hass, config_entry)
    await _advance(hass, freezer, timedelta(seconds=31))

    fetch_page.side_effect = SiteBlockedError("Amazon refused the request (status 503)")
    await _advance(hass, freezer, timedelta(minutes=61))
    state = _sensor_state(hass)
    assert state.state == "49.99"
    assert state.attributes["last_error"] == "Amazon refused the request (status 503)"

    fetch_page.side_effect = None
    fetch_page.return_value = "<html><body>Not a product</body></html>"
    await _advance(hass, freezer, timedelta(minutes=61))
    state = _sensor_state(hass)
    assert state.state == "49.99"
    assert state.attributes["last_error"] == "Page does not look like an Amazon product page"

    fetch_page.return_value = amazon_page("49,99 €")
    await _advance(hass, freezer, timedelta(minutes=61))
    assert _sensor_state(hass).attributes["last_error"] is None


async def test_state_survives_restart(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory
) -> None:
    """Price, minimum and schedule are restored after reloading."""
    await _set_up(hass, config_entry)
    await _advance(hass, freezer, timedelta(seconds=31))
    next_update = _sensor_state(hass).attributes["next_update"]

    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)

    state = _sensor_state(hass)
    assert state.state == "49.99"
    assert state.attributes["minimum_price"] == 49.99
    # The planned check (60 minutes away) is kept rather than checking at once.
    assert state.attributes["next_update"] == next_update
    assert fetch_page.await_count == 1


# ----------------------------------------------------------------------
# Offer details, picture and target price
# ----------------------------------------------------------------------

OFFER_DETAILS = """
<img id="landingImage" src="https://m.media-amazon.com/images/I/kettle.jpg">
<a id="sellerProfileTriggerId">Kettle World</a>
<span data-csa-c-delivery-price="4,99 €"></span>
"""


async def _set_target_price(hass: HomeAssistant, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"value": value}, target={"entity_id": TARGET_PRICE}, blocking=True
    )


def _state_text(hass: HomeAssistant, entity_identifier: str) -> str:
    state = hass.states.get(entity_identifier)
    assert state is not None
    return state.state


async def test_offer_details_follow_the_price(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory
) -> None:
    """Details are kept while a price is kept, and replaced with a new price."""
    fetch_page.return_value = amazon_page("49,99 €") + OFFER_DETAILS
    await _set_up(hass, config_entry)
    await _advance(hass, freezer, timedelta(seconds=31))
    attributes = _sensor_state(hass).attributes
    assert attributes["entity_picture"] == "https://m.media-amazon.com/images/I/kettle.jpg"
    assert (attributes["seller"], attributes["condition"], attributes["delivery_cost"]) == ("Kettle World", None, 4.99)

    # Out of stock: the old price is kept, and so is who asked for it.
    fetch_page.return_value = amazon_page(None)
    await _advance(hass, freezer, timedelta(minutes=61))
    attributes = _sensor_state(hass).attributes
    assert (attributes["seller"], attributes["delivery_cost"]) == ("Kettle World", 4.99)

    # A new price from an unnamed seller must not show the old seller.
    fetch_page.return_value = amazon_page("45,00 €")
    await _advance(hass, freezer, timedelta(minutes=61))
    attributes = _sensor_state(hass).attributes
    assert (attributes["seller"], attributes["delivery_cost"]) == (None, None)
    assert attributes["entity_picture"] == "https://m.media-amazon.com/images/I/kettle.jpg"


async def test_target_price(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory
) -> None:
    """The binary sensor compares the price with the target, which is saved."""
    await _set_up(hass, config_entry)
    await _set_target_price(hass, 45)
    assert _state_text(hass, BELOW_TARGET) == "unknown"  # No price yet.

    await _advance(hass, freezer, timedelta(seconds=31))
    assert float(_state_text(hass, TARGET_PRICE)) == 45
    assert _state_text(hass, BELOW_TARGET) == "off"

    fetch_page.return_value = amazon_page("45,00 €")
    await _advance(hass, freezer, timedelta(minutes=61))
    assert _state_text(hass, BELOW_TARGET) == "on"

    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done(wait_background_tasks=True)
    assert float(_state_text(hass, TARGET_PRICE)) == 45
    assert _sensor_state(hass).attributes["target_price"] == 45
    assert _state_text(hass, BELOW_TARGET) == "on"

    # Out of stock: the last price is kept but cannot be paid.
    fetch_page.return_value = amazon_page(None)
    await _advance(hass, freezer, timedelta(minutes=61))
    assert _state_text(hass, BELOW_TARGET) == "off"

    # Zero removes the target.
    await _set_target_price(hass, 0)
    assert _state_text(hass, TARGET_PRICE) == "unknown"
    assert _state_text(hass, BELOW_TARGET) == "unknown"


@pytest.mark.parametrize("blocked", [False, True])
async def test_target_price_set_during_a_check_is_kept(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, freezer: FrozenDateTimeFactory, blocked: bool
) -> None:
    """A check that was already running does not undo a new target price."""

    async def set_target_then_answer(*arguments: object) -> str:
        await _set_target_price(hass, 60)
        if blocked:
            raise SiteBlockedError("blocked")
        return amazon_page("49,99 €")

    fetch_page.side_effect = set_target_then_answer
    await _set_up(hass, config_entry)
    await _advance(hass, freezer, timedelta(seconds=31))
    assert fetch_page.await_count == 1
    assert float(_state_text(hass, TARGET_PRICE)) == 60


async def test_data_saved_by_an_older_version_loads(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page, hass_storage: dict[str, Any]
) -> None:
    """Items saved before these details existed keep their price."""
    key = f"{DOMAIN}.{config_entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"price": 49.99, "currency": "EUR", "available": True, "minimum_price": 39.99},
    }
    await _set_up(hass, config_entry)
    state = _sensor_state(hass)
    assert state.state == "49.99"
    assert state.attributes["condition"] is None
    assert _state_text(hass, TARGET_PRICE) == "unknown"


# ----------------------------------------------------------------------
# Forcing a refresh
# ----------------------------------------------------------------------


async def test_refresh_action(hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page) -> None:
    """The ``refresh_item`` action checks the price straight away."""
    await _set_up(hass, config_entry)
    await hass.services.async_call(DOMAIN, "refresh_item", target={"entity_id": SENSOR}, blocking=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    fetch_page.assert_awaited_once()
    assert _sensor_state(hass).state == "49.99"


async def test_refresh_action_rejects_other_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page
) -> None:
    """Targeting something that is not an item is an error."""
    await _set_up(hass, config_entry)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "refresh_item", target={"entity_id": "sensor.does_not_exist"}, blocking=True
        )


async def test_refresh_button(hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page) -> None:
    """Pressing the button checks the price straight away."""
    await _set_up(hass, config_entry)
    assert entity_registry.async_get(hass).async_get(BUTTON) is not None
    await hass.services.async_call("button", "press", target={"entity_id": BUTTON}, blocking=True)
    await hass.async_block_till_done(wait_background_tasks=True)
    fetch_page.assert_awaited_once()


async def test_unload_and_remove(hass: HomeAssistant, config_entry: MockConfigEntry, fetch_page) -> None:
    """An item can be unloaded and deleted cleanly."""
    await _set_up(hass, config_entry)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert config_entry.state is ConfigEntryState.NOT_LOADED
    assert await hass.config_entries.async_remove(config_entry.entry_id)


async def test_item_from_removed_retailer_reports_error(hass: HomeAssistant) -> None:
    """An item saved for a retailer that was removed (Tesco) fails clearly."""
    removed_retailer_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Bananas",
        unique_id="tesco_uk_325298325",
        data={
            CONFIGURATION_RETAILER: "tesco",
            CONFIGURATION_LOCALE: "uk",
            CONFIGURATION_ITEM_IDENTIFIER: "325298325",
        },
    )
    removed_retailer_entry.add_to_hass(hass)
    assert not await hass.config_entries.async_setup(removed_retailer_entry.entry_id)
    assert removed_retailer_entry.state is ConfigEntryState.SETUP_ERROR
    assert removed_retailer_entry.reason == "The retailer tesco is no longer supported"
