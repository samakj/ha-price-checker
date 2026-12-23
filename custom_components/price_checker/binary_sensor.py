"""The "Below target" binary sensor: tells when an item is worth buying."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import PriceCheckerConfigEntry, PriceCheckerCoordinator
from .entity import PriceCheckerEntity


async def async_setup_entry(
    home_assistant: HomeAssistant,
    config_entry: PriceCheckerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the below target sensor for an item."""
    async_add_entities([BelowTargetBinarySensor(config_entry.runtime_data)])


class BelowTargetBinarySensor(PriceCheckerEntity, BinarySensorEntity):
    """On when the item can be bought at or below its target price."""

    _attr_translation_key = "below_target"

    def __init__(self, coordinator: PriceCheckerCoordinator) -> None:
        """Create the sensor for one item."""
        super().__init__(coordinator, "_below_target")

    @property
    def is_on(self) -> bool | None:
        """Compare the prices; ``None`` without a target or a known price.

        An item that is out of stock keeps its last price, which can no
        longer be paid, so it never counts as below target.
        """
        data = self.coordinator.data
        if data.target_price is None or data.price is None:
            return None
        return bool(data.available) and data.price <= data.target_price
