"""Tests for saving API keys in Home Assistant and using them in checks.

The retailers' requests are replaced by mocks, so no network traffic happens.
"""

from __future__ import annotations

from datetime import timedelta
import json
from unittest.mock import AsyncMock, patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState, ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.price_checker.api_keys import (
    api_keys_unique_identifier,
    build_api_keys_entry_data,
    get_saved_api_keys,
)
from custom_components.price_checker.const import (
    CONFIGURATION_ITEM_IDENTIFIER,
    CONFIGURATION_LOCALE,
    CONFIGURATION_RETAILER,
    DOMAIN,
    OPTION_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_VARIATION_PERCENT,
)
from custom_components.price_checker.retailers.api_base import ApiError, ApiKeysRejectedError

EBAY_KEYS = {"client_id": "client", "client_secret": "secret"}
EBAY_URL = "https://www.ebay.co.uk/itm/123456789012"
EBAY_MODULE = "custom_components.price_checker.retailers.international.ebay.EbayRetailer"


@pytest.fixture
def validate_api_keys():
    """Replace the key check with a mock that accepts any keys."""
    with patch(f"{EBAY_MODULE}.async_validate_api_keys", new_callable=AsyncMock) as mock:
        yield mock


@pytest.fixture
def no_setup():
    """Create entries without setting them up."""
    with patch("custom_components.price_checker.async_setup_entry", return_value=True):
        yield


def _ebay_keys_entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="eBay API keys",
        unique_id=api_keys_unique_identifier("ebay"),
        data=build_api_keys_entry_data("ebay", EBAY_KEYS),
    )
    entry.add_to_hass(hass)
    return entry


async def _start_from_url(hass: HomeAssistant, url: str) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "from_url"})
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"url": url, "name": "Kettle"})


async def test_first_item_asks_for_keys_and_saves_them(hass: HomeAssistant, validate_api_keys, no_setup) -> None:
    """The first eBay item asks for keys; they are saved as their own entry."""
    result = await _start_from_url(hass, EBAY_URL)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "item_api_keys"

    validate_api_keys.side_effect = ApiKeysRejectedError("no")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(EBAY_KEYS))
    assert result["errors"] == {"base": "api_keys_rejected"}

    validate_api_keys.side_effect = None
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"client_id": " client ", "client_secret": "secret"}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Kettle"
    assert result["data"][CONFIGURATION_ITEM_IDENTIFIER] == "123456789012"
    assert get_saved_api_keys(hass, "ebay") == EBAY_KEYS
    assert len(hass.config_entries.async_entries(DOMAIN)) == 2


async def test_later_items_use_saved_keys(hass: HomeAssistant, validate_api_keys, no_setup) -> None:
    """Once keys are saved, new items from that retailer do not ask again."""
    _ebay_keys_entry(hass)
    result = await _start_from_url(hass, EBAY_URL)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    validate_api_keys.assert_not_awaited()


async def test_keys_menu_creates_then_replaces(hass: HomeAssistant, validate_api_keys, no_setup) -> None:
    """Keys can be saved from the menu, and saving again replaces them."""

    async def save(keys: dict[str, str]) -> ConfigFlowResult:
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "api_keys"})
        result = await hass.config_entries.flow.async_configure(result["flow_id"], {"retailer": "ebay"})
        assert result["step_id"] == "api_keys_entry"
        return await hass.config_entries.flow.async_configure(result["flow_id"], keys)

    result = await save(EBAY_KEYS)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "eBay API keys"

    result = await save({"client_id": "new", "client_secret": "new secret"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "api_keys_updated"
    assert get_saved_api_keys(hass, "ebay") == {"client_id": "new", "client_secret": "new secret"}
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_keys_menu_lists_only_retailers_with_keys(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "api_keys"})
    schema = result["data_schema"]
    assert schema is not None
    selector = schema.schema["retailer"]
    names = {option["value"] for option in selector.config["options"]}
    assert names == {"best_buy", "ebay", "etsy", "kroger"}


async def test_unreachable_api_is_reported(hass: HomeAssistant, validate_api_keys) -> None:
    validate_api_keys.side_effect = ApiError("down")
    result = await _start_from_url(hass, EBAY_URL)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(EBAY_KEYS))
    assert result["errors"] == {"base": "cannot_connect"}


async def test_options_flow_keeps_secret_left_empty(hass: HomeAssistant, validate_api_keys) -> None:
    """Changing the keys later keeps the saved secret when its field is left empty."""
    entry = _ebay_keys_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["step_id"] == "change_api_keys"

    result = await hass.config_entries.options.async_configure(result["flow_id"], {"client_id": "other"})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert get_saved_api_keys(hass, "ebay") == {"client_id": "other", "client_secret": "secret"}


async def test_keys_entry_sets_up_and_unloads(hass: HomeAssistant) -> None:
    entry = _ebay_keys_entry(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_check_uses_saved_keys(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> None:
    """Each check reads the saved keys, so changed keys apply at once."""
    _ebay_keys_entry(hass)
    item = MockConfigEntry(
        domain=DOMAIN,
        title="Kettle",
        unique_id="ebay_uk_123456789012",
        data={
            CONFIGURATION_RETAILER: "ebay",
            CONFIGURATION_LOCALE: "uk",
            CONFIGURATION_ITEM_IDENTIFIER: "123456789012",
        },
        options={OPTION_UPDATE_INTERVAL_MINUTES: 60, OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: 0},
    )
    item.add_to_hass(hass)
    listing = {
        "itemId": "v1|123456789012|0",
        "title": "Kettle",
        "price": {"value": "19.99", "currency": "GBP"},
        "estimatedAvailabilities": [{"estimatedAvailabilityStatus": "IN_STOCK"}],
    }
    with patch(f"{EBAY_MODULE}.async_fetch_product_data", new_callable=AsyncMock) as fetch:
        fetch.return_value = json.dumps(listing)
        assert await hass.config_entries.async_setup(item.entry_id)
        await hass.async_block_till_done(wait_background_tasks=True)
        # A new item is first checked within 30 seconds.
        freezer.tick(timedelta(seconds=31))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    assert fetch.await_args is not None
    assert fetch.await_args.args[1] == EBAY_KEYS
    state = hass.states.get("sensor.kettle")
    assert state is not None
    assert state.state == "19.99"
