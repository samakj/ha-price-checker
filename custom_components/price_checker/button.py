"""A "Refresh price" button for each item.

Pressing it does the same as the ``price_checker.refresh_item`` action for
that item: the price is checked straight away (after waiting for the site's
turn) and the regular schedule restarts from that check.
"""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import PriceCheckerConfigEntry, PriceCheckerCoordinator
from .entity import PriceCheckerEntity


async def async_setup_entry(
    home_assistant: HomeAssistant,
    config_entry: PriceCheckerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the refresh button for an item."""
    async_add_entities([RefreshButton(config_entry.runtime_data)])


class RefreshButton(PriceCheckerEntity, ButtonEntity):
    """Forces an immediate price check of one item."""

    _attr_translation_key = "refresh"

    def __init__(self, coordinator: PriceCheckerCoordinator) -> None:
        """Create the button for one item."""
        super().__init__(coordinator, "_refresh")

    async def async_press(self) -> None:
        """Start the check in the background; it may wait for the site's turn."""
        self.coordinator.config_entry.async_create_background_task(
            self.hass,
            self.coordinator.async_force_refresh(),
            f"{DOMAIN} forced refresh of {self.coordinator.config_entry.title}",
        )
