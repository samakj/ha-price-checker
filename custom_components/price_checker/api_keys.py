"""Finding the API keys saved for retailers that are read through an API.

Each such retailer's keys are saved once, in a config entry of their own
(``entry_type`` is ``api_keys``), and shared by every item from that
retailer. Items look the keys up at every check, so changed keys are used
from the next check on.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONFIGURATION_API_KEYS, CONFIGURATION_ENTRY_TYPE, CONFIGURATION_RETAILER, DOMAIN, ENTRY_TYPE_API_KEYS


def api_keys_unique_identifier(retailer_name: str) -> str:
    """Return the unique ID of a retailer's API key entry."""
    return f"api_keys_{retailer_name}"


def is_api_keys_entry(config_entry: ConfigEntry[Any]) -> bool:
    """Return ``True`` for an API key entry, ``False`` for an item."""
    return bool(config_entry.data.get(CONFIGURATION_ENTRY_TYPE) == ENTRY_TYPE_API_KEYS)


def build_api_keys_entry_data(retailer_name: str, api_keys: dict[str, str]) -> dict[str, Any]:
    """Return the ``data`` of a retailer's API key entry."""
    return {
        CONFIGURATION_ENTRY_TYPE: ENTRY_TYPE_API_KEYS,
        CONFIGURATION_RETAILER: retailer_name,
        CONFIGURATION_API_KEYS: dict(api_keys),
    }


def find_api_keys_entry(home_assistant: HomeAssistant, retailer_name: str) -> ConfigEntry[Any] | None:
    """Return the retailer's API key entry, or ``None`` when no keys are saved."""
    return home_assistant.config_entries.async_entry_for_domain_unique_id(
        DOMAIN, api_keys_unique_identifier(retailer_name)
    )


def get_saved_api_keys(home_assistant: HomeAssistant, retailer_name: str) -> dict[str, str] | None:
    """Return the retailer's saved API keys, or ``None`` when there are none."""
    config_entry = find_api_keys_entry(home_assistant, retailer_name)
    if config_entry is None:
        return None
    return dict(config_entry.data[CONFIGURATION_API_KEYS])
