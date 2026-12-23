"""The target price of each item: the price the user is waiting for.

It is saved with the rest of the item's data. The "Below target" binary
sensor compares it with the current price.
"""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import MAXIMUM_TARGET_PRICE
from .coordinator import PriceCheckerConfigEntry, PriceCheckerCoordinator
from .entity import PriceCheckerEntity


async def async_setup_entry(
    home_assistant: HomeAssistant,
    config_entry: PriceCheckerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the target price for an item."""
    async_add_entities([TargetPriceNumber(config_entry.runtime_data)])


class TargetPriceNumber(PriceCheckerEntity, NumberEntity):
    """Lets the user set an item's target price. Zero means no target.

    Home Assistant cannot empty a number once it has a value, so zero is used
    to remove the target; the state then becomes unknown.
    """

    _attr_translation_key = "target_price"
    _attr_mode = NumberMode.BOX
    _attr_native_min_value = 0
    _attr_native_max_value = MAXIMUM_TARGET_PRICE
    _attr_native_step = 0.01

    def __init__(self, coordinator: PriceCheckerCoordinator) -> None:
        """Create the target price for one item."""
        super().__init__(coordinator, "_target_price")
        self._attr_native_unit_of_measurement = coordinator.currency

    @property
    def native_value(self) -> float | None:
        """Return the target price, or ``None`` when there is none."""
        return self.coordinator.data.target_price

    async def async_set_native_value(self, value: float) -> None:
        """Save a new target price."""
        await self.coordinator.async_set_target_price(value or None)
