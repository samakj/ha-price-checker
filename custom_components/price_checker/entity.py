"""Base entity shared by all entities of an item.

The entities belong to one device per item, named after the item, so they
are grouped together in the user interface.
"""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import PriceCheckerCoordinator


class PriceCheckerEntity(CoordinatorEntity[PriceCheckerCoordinator]):
    """Links an entity to its item's coordinator and device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: PriceCheckerCoordinator, unique_identifier_suffix: str) -> None:
        """Create the entity; the suffix keeps unique identifiers apart."""
        super().__init__(coordinator)
        config_entry = coordinator.config_entry
        self._attr_unique_id = f"{config_entry.unique_id}{unique_identifier_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, config_entry.entry_id)},
            name=config_entry.title,
            manufacturer=coordinator.retailer.display_name,
            model=f"{coordinator.retailer.display_name} {coordinator.locale_code}",
            serial_number=coordinator.item_identifier,
            configuration_url=coordinator.url,
            entry_type=DeviceEntryType.SERVICE,
        )
