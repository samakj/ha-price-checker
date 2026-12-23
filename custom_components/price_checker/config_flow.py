"""User interface for adding items, saving API keys and changing settings.

Adding starts with a menu offering three choices:

* ``from_url``: paste the product page address. The retailer, locale and
  item identifier are worked out from it.
* ``manual_retailer`` then ``manual_item``: pick the retailer, then its
  locale, then type the item identifier.
* ``api_keys`` then ``api_keys_entry``: save, or replace, the keys of a
  retailer that is read through the shop's API.

The first two routes end in ``_async_create_item``, which creates one config
entry per item. The same item cannot be added twice. When the item's
retailer needs API keys and none are saved yet, ``item_api_keys`` asks for
them first. They are checked against the shop's API, then saved in a config
entry of their own (through ``async_step_import``) so later items from that
retailer use them without asking again.

Each config entry's "Configure" button opens an options flow: for an item,
the update interval and its random variation; for saved API keys, the keys.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    SOURCE_IMPORT,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous

from .api_keys import (
    api_keys_unique_identifier,
    build_api_keys_entry_data,
    find_api_keys_entry,
    is_api_keys_entry,
)
from .const import (
    CONFIGURATION_API_KEYS,
    CONFIGURATION_ITEM_IDENTIFIER,
    CONFIGURATION_LOCALE,
    CONFIGURATION_NAME,
    CONFIGURATION_RETAILER,
    CONFIGURATION_URL,
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DEFAULT_UPDATE_INTERVAL_VARIATION_PERCENT,
    DOMAIN,
    MAXIMUM_UPDATE_INTERVAL_MINUTES,
    MAXIMUM_UPDATE_INTERVAL_VARIATION_PERCENT,
    MINIMUM_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_VARIATION_PERCENT,
)
from .retailers import (
    ApiError,
    ApiKeysRejectedError,
    ApiRetailer,
    LocaleCode,
    Retailer,
    find_retailer_for_url,
    get_all_retailers,
    get_retailer,
)

_DEFAULT_OPTIONS = {
    OPTION_UPDATE_INTERVAL_MINUTES: DEFAULT_UPDATE_INTERVAL_MINUTES,
    OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: DEFAULT_UPDATE_INTERVAL_VARIATION_PERCENT,
}


class PriceCheckerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Adds one item, or one retailer's API keys, per run."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no retailer chosen."""
        self._retailer: Retailer | None = None
        # An item waiting for its retailer's API keys: locale, identifier, name.
        self._pending_item: tuple[LocaleCode, str, str | None] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the flow used by the entry's "Configure" button."""
        if is_api_keys_entry(config_entry):
            return ApiKeysOptionsFlow()
        return PriceCheckerOptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask what the user wants to add."""
        return self.async_show_menu(step_id="user", menu_options=["from_url", "manual_retailer", "api_keys"])

    # ------------------------------------------------------------------
    # Adding an item
    # ------------------------------------------------------------------

    async def async_step_from_url(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Add an item from its product page address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            match = find_retailer_for_url(user_input[CONFIGURATION_URL])
            if match is None:
                errors[CONFIGURATION_URL] = "unsupported_url"
            else:
                retailer, locale_code, item_identifier = match
                return await self._async_create_item(
                    retailer, locale_code, item_identifier, user_input.get(CONFIGURATION_NAME)
                )

        schema = voluptuous.Schema(
            {
                voluptuous.Required(CONFIGURATION_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
                voluptuous.Optional(CONFIGURATION_NAME): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="from_url",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders={"retailers": _describe_supported_retailers()},
        )

    async def async_step_manual_retailer(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """First manual step: choose the retailer."""
        if user_input is not None:
            self._retailer = get_retailer(user_input[CONFIGURATION_RETAILER])
            return await self.async_step_manual_item()

        retailer_options = [
            SelectOptionDict(value=retailer.name, label=_retailer_label(retailer)) for retailer in get_all_retailers()
        ]
        return self.async_show_form(
            step_id="manual_retailer",
            data_schema=voluptuous.Schema(
                {
                    voluptuous.Required(CONFIGURATION_RETAILER): SelectSelector(
                        SelectSelectorConfig(options=retailer_options, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_manual_item(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Second manual step: choose the locale and enter the item identifier."""
        retailer = self._retailer
        assert retailer is not None
        errors: dict[str, str] = {}

        if user_input is not None:
            locale_code = LocaleCode(user_input[CONFIGURATION_LOCALE])
            # Round trip the identifier through the retailer's own address
            # builder and parser: this both checks and normalises it.
            parsed = retailer.parse_url(
                retailer.build_item_url(user_input[CONFIGURATION_ITEM_IDENTIFIER].strip(), locale_code)
            )
            if parsed is None:
                errors[CONFIGURATION_ITEM_IDENTIFIER] = "invalid_item_identifier"
            else:
                return await self._async_create_item(
                    retailer, locale_code, parsed[1], user_input.get(CONFIGURATION_NAME)
                )

        locale_options = [
            SelectOptionDict(value=locale.code, label=f"{locale.code} ({locale.host_name})")
            for locale in retailer.locales.values()
        ]
        schema = voluptuous.Schema(
            {
                voluptuous.Required(CONFIGURATION_LOCALE): SelectSelector(
                    SelectSelectorConfig(options=locale_options, mode=SelectSelectorMode.DROPDOWN)
                ),
                voluptuous.Required(CONFIGURATION_ITEM_IDENTIFIER): TextSelector(),
                voluptuous.Optional(CONFIGURATION_NAME): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="manual_item",
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
            description_placeholders={
                "retailer": retailer.display_name,
                "item_identifier_description": retailer.item_identifier_description,
            },
        )

    async def _async_create_item(
        self, retailer: Retailer, locale_code: LocaleCode, item_identifier: str, name: str | None
    ) -> ConfigFlowResult:
        """Create the item, refusing duplicates and asking for API keys first if needed."""
        await self.async_set_unique_id(f"{retailer.name}_{locale_code}_{item_identifier}")
        self._abort_if_unique_id_configured()
        if retailer.requires_api_keys and find_api_keys_entry(self.hass, retailer.name) is None:
            self._retailer = retailer
            self._pending_item = (locale_code, item_identifier, name)
            return await self.async_step_item_api_keys()
        return self._create_item_entry(retailer, locale_code, item_identifier, name)

    def _create_item_entry(
        self, retailer: Retailer, locale_code: LocaleCode, item_identifier: str, name: str | None
    ) -> ConfigFlowResult:
        """Create the item's config entry."""
        title = (name or "").strip() or f"{retailer.display_name} {locale_code} {item_identifier}"
        return self.async_create_entry(
            title=title,
            data={
                CONFIGURATION_RETAILER: retailer.name,
                CONFIGURATION_LOCALE: locale_code.value,
                CONFIGURATION_ITEM_IDENTIFIER: item_identifier,
            },
            options=dict(_DEFAULT_OPTIONS),
        )

    async def async_step_item_api_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask for the API keys of a new item's retailer, save them, then add the item."""
        retailer = self._api_retailer()
        assert self._pending_item is not None
        errors: dict[str, str] = {}
        if user_input is not None:
            api_keys = _clean_api_keys(user_input)
            errors = await _async_validate_api_keys(self.hass, retailer, api_keys)
            if not errors:
                # Save the keys as their own entry, through a separate flow:
                # one flow can only create one entry.
                await self.hass.config_entries.flow.async_init(
                    DOMAIN,
                    context={"source": SOURCE_IMPORT},
                    data={CONFIGURATION_RETAILER: retailer.name, CONFIGURATION_API_KEYS: api_keys},
                )
                return self._create_item_entry(retailer, *self._pending_item)

        return self.async_show_form(
            step_id="item_api_keys",
            data_schema=_build_api_keys_schema(retailer),
            errors=errors,
            description_placeholders=_api_keys_placeholders(retailer),
        )

    # ------------------------------------------------------------------
    # Saving API keys
    # ------------------------------------------------------------------

    async def async_step_api_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose which retailer's API keys to save or replace."""
        if user_input is not None:
            self._retailer = get_retailer(user_input[CONFIGURATION_RETAILER])
            return await self.async_step_api_keys_entry()

        retailer_options = [
            SelectOptionDict(value=retailer.name, label=retailer.display_name)
            for retailer in get_all_retailers()
            if retailer.requires_api_keys
        ]
        return self.async_show_form(
            step_id="api_keys",
            data_schema=voluptuous.Schema(
                {
                    voluptuous.Required(CONFIGURATION_RETAILER): SelectSelector(
                        SelectSelectorConfig(options=retailer_options, mode=SelectSelectorMode.DROPDOWN)
                    )
                }
            ),
        )

    async def async_step_api_keys_entry(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Enter the keys; replace the saved ones if there are any."""
        retailer = self._api_retailer()
        errors: dict[str, str] = {}
        if user_input is not None:
            api_keys = _clean_api_keys(user_input)
            errors = await _async_validate_api_keys(self.hass, retailer, api_keys)
            if not errors:
                existing_entry = find_api_keys_entry(self.hass, retailer.name)
                if existing_entry is not None:
                    self.hass.config_entries.async_update_entry(
                        existing_entry, data=build_api_keys_entry_data(retailer.name, api_keys)
                    )
                    return self.async_abort(
                        reason="api_keys_updated", description_placeholders={"retailer": retailer.display_name}
                    )
                await self.async_set_unique_id(api_keys_unique_identifier(retailer.name))
                return self._create_api_keys_entry(retailer, api_keys)

        return self.async_show_form(
            step_id="api_keys_entry",
            data_schema=_build_api_keys_schema(retailer),
            errors=errors,
            description_placeholders=_api_keys_placeholders(retailer),
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Save API keys entered while adding an item (see ``async_step_item_api_keys``)."""
        retailer = get_retailer(import_data[CONFIGURATION_RETAILER])
        await self.async_set_unique_id(api_keys_unique_identifier(retailer.name))
        self._abort_if_unique_id_configured()
        return self._create_api_keys_entry(retailer, import_data[CONFIGURATION_API_KEYS])

    def _create_api_keys_entry(self, retailer: Retailer, api_keys: dict[str, str]) -> ConfigFlowResult:
        """Create the config entry holding a retailer's keys."""
        return self.async_create_entry(
            title=f"{retailer.display_name} API keys", data=build_api_keys_entry_data(retailer.name, api_keys)
        )

    def _api_retailer(self) -> ApiRetailer:
        """Return the chosen retailer, which must be read through an API."""
        assert isinstance(self._retailer, ApiRetailer)
        return self._retailer


class PriceCheckerOptionsFlow(OptionsFlow):
    """Changes how often an item is checked."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show and save the interval settings."""
        if user_input is not None:
            return self.async_create_entry(data={key: int(value) for key, value in user_input.items()})

        schema = voluptuous.Schema(
            {
                voluptuous.Required(OPTION_UPDATE_INTERVAL_MINUTES): NumberSelector(
                    NumberSelectorConfig(
                        min=MINIMUM_UPDATE_INTERVAL_MINUTES,
                        max=MAXIMUM_UPDATE_INTERVAL_MINUTES,
                        step=1,
                        mode=NumberSelectorMode.BOX,
                        unit_of_measurement="minutes",
                    )
                ),
                voluptuous.Required(OPTION_UPDATE_INTERVAL_VARIATION_PERCENT): NumberSelector(
                    NumberSelectorConfig(
                        min=0,
                        max=MAXIMUM_UPDATE_INTERVAL_VARIATION_PERCENT,
                        step=1,
                        mode=NumberSelectorMode.SLIDER,
                        unit_of_measurement="%",
                    )
                ),
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(schema, {**_DEFAULT_OPTIONS, **self.config_entry.options}),
        )


class ApiKeysOptionsFlow(OptionsFlow):
    """Changes a retailer's saved API keys."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the keys form (its own step, as ``init`` is the item form's)."""
        return await self.async_step_change_api_keys()

    async def async_step_change_api_keys(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the saved keys, secrets hidden, and save the changes."""
        retailer = get_retailer(self.config_entry.data[CONFIGURATION_RETAILER])
        assert isinstance(retailer, ApiRetailer)
        saved_api_keys: dict[str, str] = dict(self.config_entry.data[CONFIGURATION_API_KEYS])
        errors: dict[str, str] = {}

        if user_input is not None:
            # A secret left empty keeps the saved one.
            entered = {key: value for key, value in _clean_api_keys(user_input).items() if value}
            api_keys = {**saved_api_keys, **entered}
            errors = await _async_validate_api_keys(self.hass, retailer, api_keys)
            if not errors:
                self.hass.config_entries.async_update_entry(
                    self.config_entry, data=build_api_keys_entry_data(retailer.name, api_keys)
                )
                return self.async_create_entry(data={})

        shown_values = {
            field.key: saved_api_keys.get(field.key) for field in retailer.api_key_fields if not field.secret
        }
        return self.async_show_form(
            step_id="change_api_keys",
            data_schema=self.add_suggested_values_to_schema(
                _build_api_keys_schema(retailer, secrets_optional=True), shown_values
            ),
            errors=errors,
            description_placeholders=_api_keys_placeholders(retailer),
        )


def _build_api_keys_schema(retailer: ApiRetailer, secrets_optional: bool = False) -> voluptuous.Schema:
    """Return a form with one field per key; secrets are password fields."""
    fields: dict[Any, Any] = {}
    for field in retailer.api_key_fields:
        marker = voluptuous.Optional if field.secret and secrets_optional else voluptuous.Required
        text_type = TextSelectorType.PASSWORD if field.secret else TextSelectorType.TEXT
        fields[marker(field.key)] = TextSelector(TextSelectorConfig(type=text_type))
    return voluptuous.Schema(fields)


def _clean_api_keys(user_input: dict[str, Any]) -> dict[str, str]:
    """Remove spaces copied along with the keys."""
    return {key: str(value).strip() for key, value in user_input.items()}


async def _async_validate_api_keys(
    home_assistant: HomeAssistant, retailer: ApiRetailer, api_keys: dict[str, str]
) -> dict[str, str]:
    """Try the keys against the shop's API; return form errors, if any."""
    try:
        await retailer.async_validate_api_keys(async_get_clientsession(home_assistant), api_keys)
    except ApiKeysRejectedError as error:
        return {error.field or "base": "api_keys_rejected"}
    except ApiError:
        return {"base": "cannot_connect"}
    return {}


def _api_keys_placeholders(retailer: ApiRetailer) -> dict[str, str]:
    """Placeholders for the key forms' title and description."""
    return {"retailer": retailer.display_name, "instructions": retailer.api_key_instructions}


def _retailer_label(retailer: Retailer) -> str:
    """The retailer's name, marked when it needs API keys."""
    return f"{retailer.display_name} (needs API keys)" if retailer.requires_api_keys else retailer.display_name


def _describe_supported_retailers() -> str:
    """List retailers and their locales for the form description."""
    return ", ".join(f"{_retailer_label(retailer)} [{', '.join(retailer.locales)}]" for retailer in get_all_retailers())
