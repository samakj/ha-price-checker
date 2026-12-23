"""Price Checker: track the price of items in online shops.

How the pieces fit together (see ``docs/architecture.md`` for more detail):

* ``config_flow.py`` lets the user add an item. Each item is its own config
  entry. Retailers read through an API also have one config entry holding
  their saved keys (see ``api_keys.py``); nothing runs for those.
* ``async_setup`` (once per Home Assistant start) creates the shared
  ``Scraper`` and registers the ``price_checker.refresh_item`` action.
* ``async_setup_entry`` (once per item) creates a
  ``PriceCheckerCoordinator`` for the item and sets up its price sensor,
  target price, below target sensor and refresh button.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryError, ServiceValidationError
from homeassistant.helpers import config_validation, entity_registry
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api_keys import is_api_keys_entry
from .const import CONFIGURATION_RETAILER, DATA_SCRAPER, DOMAIN, SERVICE_REFRESH_ITEM, STORAGE_VERSION
from .coordinator import PriceCheckerConfigEntry, PriceCheckerCoordinator
from .retailers import get_retailer
from .scraper import Scraper

try:
    from homeassistant.helpers.target import (  # type: ignore[import-not-found, unused-ignore]
        TargetSelection,
        async_extract_referenced_entity_ids,
    )
except ImportError:
    # Older Home Assistant versions have this function in ``helpers.service``,
    # taking the action call itself. It was removed from there in 2026.8.
    from homeassistant.helpers import service

    def _extract_entity_identifiers(home_assistant: HomeAssistant, call: ServiceCall) -> set[str]:
        """Return the entities an action targets, directly or through a device or area."""
        selected = service.async_extract_referenced_entity_ids(home_assistant, call)
        return selected.referenced | selected.indirectly_referenced

else:

    def _extract_entity_identifiers(home_assistant: HomeAssistant, call: ServiceCall) -> set[str]:
        """Return the entities an action targets, directly or through a device or area."""
        selected = async_extract_referenced_entity_ids(home_assistant, TargetSelection(call.data))
        return set(selected.referenced | selected.indirectly_referenced)


PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER, Platform.BUTTON]

CONFIG_SCHEMA = config_validation.config_entry_only_config_schema(DOMAIN)


async def async_setup(home_assistant: HomeAssistant, config: ConfigType) -> bool:
    """Create the shared scraper and register the refresh action."""
    scraper = Scraper()
    home_assistant.data.setdefault(DOMAIN, {})[DATA_SCRAPER] = scraper

    async def async_close_scraper(event: Event) -> None:
        await scraper.async_close()

    home_assistant.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, async_close_scraper)

    async def async_handle_refresh_item(call: ServiceCall) -> None:
        """Start a price check for every targeted item.

        Checks run in the background because each one waits for its turn on
        the site, which can take a minute or more.
        """
        entity_identifiers = _extract_entity_identifiers(home_assistant, call)
        registry = entity_registry.async_get(home_assistant)

        coordinators: dict[str, PriceCheckerCoordinator] = {}
        for entity_identifier in entity_identifiers:
            registry_entry = registry.async_get(entity_identifier)
            if registry_entry is None or registry_entry.platform != DOMAIN:
                continue
            config_entry = home_assistant.config_entries.async_get_entry(registry_entry.config_entry_id or "")
            if config_entry is None or config_entry.state is not ConfigEntryState.LOADED:
                continue
            coordinators[config_entry.entry_id] = config_entry.runtime_data

        if not coordinators:
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="no_items_selected")
        for coordinator in coordinators.values():
            coordinator.config_entry.async_create_background_task(
                home_assistant,
                coordinator.async_force_refresh(),
                f"{DOMAIN} forced refresh of {coordinator.config_entry.title}",
            )

    home_assistant.services.async_register(DOMAIN, SERVICE_REFRESH_ITEM, async_handle_refresh_item)
    return True


async def async_setup_entry(home_assistant: HomeAssistant, config_entry: PriceCheckerConfigEntry) -> bool:
    """Set up one item, or accept a retailer's saved API keys."""
    retailer_name = config_entry.data[CONFIGURATION_RETAILER]
    try:
        get_retailer(retailer_name)
    except KeyError as error:
        # The retailer was removed from the integration (for example Tesco,
        # which blocks its requests). Delete the item and add it again from a
        # supported retailer.
        raise ConfigEntryError(f"The retailer {retailer_name} is no longer supported") from error
    if is_api_keys_entry(config_entry):
        # Nothing runs for saved keys: items read them at each check.
        return True
    coordinator = PriceCheckerCoordinator(home_assistant, config_entry, home_assistant.data[DOMAIN][DATA_SCRAPER])
    # The first check is not done here: it is scheduled after a random delay
    # so that starting Home Assistant does not fire every request at once.
    await coordinator.async_load()
    config_entry.runtime_data = coordinator

    await home_assistant.config_entries.async_forward_entry_setups(config_entry, PLATFORMS)
    config_entry.async_on_unload(config_entry.add_update_listener(_async_reload_on_options_change))
    return True


async def async_unload_entry(home_assistant: HomeAssistant, config_entry: PriceCheckerConfigEntry) -> bool:
    """Unload one item. API key entries have nothing to unload."""
    if is_api_keys_entry(config_entry):
        return True
    return await home_assistant.config_entries.async_unload_platforms(config_entry, PLATFORMS)


async def async_remove_entry(home_assistant: HomeAssistant, config_entry: PriceCheckerConfigEntry) -> None:
    """Delete the item's saved price history when the item is deleted."""
    if is_api_keys_entry(config_entry):
        return
    await Store(home_assistant, STORAGE_VERSION, f"{DOMAIN}.{config_entry.entry_id}").async_remove()


async def _async_reload_on_options_change(home_assistant: HomeAssistant, config_entry: PriceCheckerConfigEntry) -> None:
    """Apply a new update interval by reloading the item."""
    await home_assistant.config_entries.async_reload(config_entry.entry_id)
