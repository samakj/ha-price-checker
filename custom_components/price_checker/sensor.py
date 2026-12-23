"""The price sensor: one per item.

The state is the current price. Everything else about the item is exposed as
state attributes (see the table in ``README.md``).
"""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    ATTRIBUTE_AVAILABLE,
    ATTRIBUTE_CONDITION,
    ATTRIBUTE_DELIVERY_COST,
    ATTRIBUTE_ITEM_IDENTIFIER,
    ATTRIBUTE_LAST_ERROR,
    ATTRIBUTE_LAST_UPDATED,
    ATTRIBUTE_MINIMUM_PRICE,
    ATTRIBUTE_MINIMUM_PRICE_DATE,
    ATTRIBUTE_NEXT_UPDATE,
    ATTRIBUTE_PRODUCT_NAME,
    ATTRIBUTE_RETAILER,
    ATTRIBUTE_RETAILER_LOCALE,
    ATTRIBUTE_SELLER,
    ATTRIBUTE_TARGET_PRICE,
    ATTRIBUTE_URL,
)
from .coordinator import PriceCheckerConfigEntry, PriceCheckerCoordinator
from .entity import PriceCheckerEntity


async def async_setup_entry(
    home_assistant: HomeAssistant,
    config_entry: PriceCheckerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add the price sensor for an item."""
    async_add_entities([PriceSensor(config_entry.runtime_data)])


class PriceSensor(PriceCheckerEntity, SensorEntity):
    """Shows an item's price, with details as attributes.

    It uses the ``measurement`` state class so Home Assistant keeps long term
    statistics and draws a price history graph. It deliberately has no
    ``monetary`` device class, because Home Assistant only allows that device
    class with the ``total`` state class, which is meant for running totals
    rather than prices.
    """

    _attr_name = None  # The sensor is the main feature, so it uses the device name.
    _attr_translation_key = "price"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_suggested_display_precision = 2

    def __init__(self, coordinator: PriceCheckerCoordinator) -> None:
        """Create the sensor for one item."""
        super().__init__(coordinator, "")
        # The unit is fixed when the sensor is created. Changing a sensor's
        # unit later would split its statistics, so a currency reported by
        # the page is only shown in the attributes.
        self._attr_native_unit_of_measurement = coordinator.currency

    @property
    def native_value(self) -> float | None:
        """Return the latest known price."""
        return self.coordinator.data.price

    @property
    def entity_picture(self) -> str | None:
        """Return the product's picture, loaded straight from the shop."""
        return self.coordinator.data.image_url

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the item details shown alongside the price."""
        data = self.coordinator.data
        coordinator = self.coordinator
        return {
            ATTRIBUTE_MINIMUM_PRICE: data.minimum_price,
            ATTRIBUTE_MINIMUM_PRICE_DATE: data.minimum_price_date,
            ATTRIBUTE_LAST_UPDATED: data.last_updated,
            ATTRIBUTE_NEXT_UPDATE: data.next_update,
            ATTRIBUTE_AVAILABLE: data.available,
            ATTRIBUTE_RETAILER: coordinator.retailer.display_name,
            ATTRIBUTE_RETAILER_LOCALE: coordinator.locale_code,
            ATTRIBUTE_ITEM_IDENTIFIER: coordinator.item_identifier,
            ATTRIBUTE_PRODUCT_NAME: data.product_name,
            ATTRIBUTE_SELLER: data.seller,
            ATTRIBUTE_CONDITION: data.condition,
            ATTRIBUTE_DELIVERY_COST: data.delivery_cost,
            ATTRIBUTE_TARGET_PRICE: data.target_price,
            ATTRIBUTE_URL: coordinator.url,
            ATTRIBUTE_LAST_ERROR: data.last_error,
        }
