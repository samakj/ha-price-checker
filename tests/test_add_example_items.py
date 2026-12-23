"""Tests for ``scripts/add_example_items.py``, against Home Assistant's own web server."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry, device_registry
from homeassistant.setup import async_setup_component
import pytest

from custom_components.price_checker.const import DOMAIN
from custom_components.price_checker.retailers import get_all_retailers
from scripts.add_example_items import SetupError, async_add_example_items, read_example_items


@pytest.fixture
async def address(hass: HomeAssistant, socket_enabled, hass_client):
    """Start Home Assistant's web server, without letting anything contact a shop."""
    with patch("custom_components.price_checker.scraper.Scraper.async_fetch_page", new_callable=AsyncMock):
        assert await async_setup_component(hass, "websocket_api", {})
        assert await async_setup_component(hass, "config", {})
        client = await hass_client()
        yield str(client.make_url("/"))
        for entry in hass.config_entries.async_entries(DOMAIN):
            await hass.config_entries.async_unload(entry.entry_id)


def test_every_retailer_has_an_example_item() -> None:
    """The file names every retailer, with identifiers the retailers accept."""
    items = read_example_items()
    assert {item.retailer.name for item in items} == {retailer.name for retailer in get_all_retailers()}
    for item in items:
        if item.item_identifier is not None:
            assert item.retailer.parse_url(item.url) == (item.locale_code, item.item_identifier)


async def test_items_are_added_to_the_area(hass: HomeAssistant, address, hass_access_token, capsys) -> None:
    """Every item without API keys is added once, in the area."""
    area = area_registry.async_get(hass).async_create("Test")
    items = read_example_items()
    assert await async_add_example_items(address, hass_access_token, "test", items) == 0
    assert "40 added, 0 already there, 4 skipped" in capsys.readouterr().out

    devices = device_registry.async_get(hass)
    in_area = device_registry.async_entries_for_area(devices, area.id)
    assert len(in_area) == len(hass.config_entries.async_entries(DOMAIN)) == 40
    assert "Test Aldi" in {device.name for device in in_area}
    assert not hass.config_entries.flow.async_progress()

    # Running it again changes nothing, and leaves an item moved elsewhere alone.
    other_area = area_registry.async_get(hass).async_create("Kitchen")
    devices.async_update_device(in_area[0].id, area_id=other_area.id)
    assert await async_add_example_items(address, hass_access_token, "Test", items) == 0
    assert "0 added, 40 already there, 4 skipped" in capsys.readouterr().out
    assert len(device_registry.async_entries_for_area(devices, area.id)) == 39


async def test_nothing_is_added_without_the_area(hass: HomeAssistant, address, hass_access_token) -> None:
    """A missing area or a wrong token stops the script before it adds anything."""
    with pytest.raises(SetupError, match="no area called 'Test'"):
        await async_add_example_items(address, hass_access_token, "Test", read_example_items(["aldi"]))
    with pytest.raises(SetupError, match="access token"):
        await async_add_example_items(address, "wrong", "Test", read_example_items(["aldi"]))
    assert not hass.config_entries.async_entries(DOMAIN)
