"""eBay retailer, read through eBay's Browse API (needs API keys).

eBay blocks plain page requests, but its Browse API returns any listing's
price. The user creates a free eBay developer account and enters the
production keyset's client ID and client secret.

Items are identified by the listing number after ``/itm/``, for example
``123456789012`` in ``https://www.ebay.co.uk/itm/123456789012``. A listing
with several options (sizes, colours) has a ``var=`` number for each option
in its address; that option is tracked as ``123456789012-987654321098``.
Without one, the lowest priced option is reported.
"""

from __future__ import annotations

import html as html_entities
import json
import re
from typing import Any

import aiohttp

from ..api_base import ApiKeyField, ApiKeys, ClientCredentialsApiRetailer, load_json, parse_amount
from ..base import Currency, ItemCondition, LocaleCode, ProductInformation, ProductPageParseError, RetailerLocale

#: eBay's name for each locale's marketplace, sent with every request so
#: prices come in that marketplace's currency.
_MARKETPLACE_IDENTIFIERS = {
    LocaleCode.UNITED_KINGDOM: "EBAY_GB",
    LocaleCode.UNITED_STATES: "EBAY_US",
    LocaleCode.GERMANY: "EBAY_DE",
    LocaleCode.FRANCE: "EBAY_FR",
    LocaleCode.ITALY: "EBAY_IT",
    LocaleCode.SPAIN: "EBAY_ES",
    LocaleCode.NETHERLANDS: "EBAY_NL",
    LocaleCode.AUSTRIA: "EBAY_AT",
    LocaleCode.SWITZERLAND: "EBAY_CH",
    LocaleCode.IRELAND: "EBAY_IE",
    LocaleCode.POLAND: "EBAY_PL",
    LocaleCode.AUSTRALIA: "EBAY_AU",
    LocaleCode.CANADA: "EBAY_CA",
}

#: eBay's error for a listing with several options, asked for without one.
_ITEM_HAS_OPTIONS_ERROR = 11006

_IN_STOCK_STATUSES = frozenset({"IN_STOCK", "LIMITED_STOCK"})

_ITEM_PATTERN = re.compile(r"^/itm/(?:[^/?#]+/)?(\d{9,19})(?:[/?#]|$)")
_OPTION_PATTERN = re.compile(r"[?&]var=(\d+)")


class EbayRetailer(ClientCredentialsApiRetailer):
    """eBay marketplaces, through the Browse API."""

    name = "ebay"
    display_name = "eBay"
    item_identifier_description = (
        "The number after '/itm/' in the listing address, for example 123456789012. For one option of a "
        "listing with several (sizes, colours), add '-' and the number after 'var=', for example "
        "123456789012-987654321098. Pasting the address is easiest."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.ebay.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        ),
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.ebay.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        ),
        LocaleCode.GERMANY: RetailerLocale(LocaleCode.GERMANY, "www.ebay.de", Currency.EURO, "de-DE,de;q=0.9"),
        LocaleCode.FRANCE: RetailerLocale(LocaleCode.FRANCE, "www.ebay.fr", Currency.EURO, "fr-FR,fr;q=0.9"),
        LocaleCode.ITALY: RetailerLocale(LocaleCode.ITALY, "www.ebay.it", Currency.EURO, "it-IT,it;q=0.9"),
        LocaleCode.SPAIN: RetailerLocale(LocaleCode.SPAIN, "www.ebay.es", Currency.EURO, "es-ES,es;q=0.9"),
        LocaleCode.NETHERLANDS: RetailerLocale(LocaleCode.NETHERLANDS, "www.ebay.nl", Currency.EURO, "nl-NL,nl;q=0.9"),
        LocaleCode.AUSTRIA: RetailerLocale(LocaleCode.AUSTRIA, "www.ebay.at", Currency.EURO, "de-AT,de;q=0.9"),
        LocaleCode.SWITZERLAND: RetailerLocale(
            LocaleCode.SWITZERLAND, "www.ebay.ch", Currency.SWISS_FRANC, "de-CH,de;q=0.9"
        ),
        LocaleCode.IRELAND: RetailerLocale(LocaleCode.IRELAND, "www.ebay.ie", Currency.EURO, "en-IE,en;q=0.9"),
        LocaleCode.POLAND: RetailerLocale(LocaleCode.POLAND, "www.ebay.pl", Currency.POLISH_ZLOTY, "pl-PL,pl;q=0.9"),
        LocaleCode.AUSTRALIA: RetailerLocale(
            LocaleCode.AUSTRALIA, "www.ebay.com.au", Currency.AUSTRALIAN_DOLLAR, "en-AU,en;q=0.9"
        ),
        LocaleCode.CANADA: RetailerLocale(LocaleCode.CANADA, "www.ebay.ca", Currency.CANADIAN_DOLLAR, "en-CA,en;q=0.9"),
    }

    api_key_fields = (ApiKeyField("client_id", secret=False), ApiKeyField("client_secret", secret=True))
    api_key_instructions = (
        "Create a free account at developer.ebay.com, then under Application Keys create a Production "
        "keyset. Enter its App ID as the client ID and its Cert ID as the client secret. Before eBay "
        "enables the keyset it asks about marketplace account deletion notifications: apply for the "
        "exemption, because Price Checker keeps no eBay user data."
    )

    api_address = "https://api.ebay.com"
    token_path = "/identity/v1/oauth2/token"
    token_scope = "https://api.ebay.com/oauth/api_scope"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return the listing address, with the option when there is one."""
        listing, _, option = item_identifier.partition("-")
        url = f"https://{self.get_locale(locale_code).host_name}/itm/{listing}"
        return f"{url}?var={option}" if option else url

    def extract_item_identifier(self, path: str) -> str | None:
        """Read the listing number, and the option number when given."""
        match = _ITEM_PATTERN.match(path)
        if match is None:
            return None
        option = _OPTION_PATTERN.search(path)
        if option is not None and option.group(1) != "0":
            return f"{match.group(1)}-{option.group(1)}"
        return match.group(1)

    async def async_fetch_product_data(
        self, session: aiohttp.ClientSession, api_keys: ApiKeys, locale_code: LocaleCode, item_identifier: str
    ) -> str:
        """Ask for the listing; for a listing with options, ask for all of them."""
        listing, _, option = item_identifier.partition("-")
        headers = {"X-EBAY-C-MARKETPLACE-ID": _MARKETPLACE_IDENTIFIERS[locale_code]}
        parameters = {"legacy_item_id": listing}
        if option:
            parameters["legacy_variation_id"] = option
        status, body = await self.async_send_with_token(
            session,
            api_keys,
            f"{self.api_address}/buy/browse/v1/item/get_item_by_legacy_id",
            params=parameters,
            headers=headers,
        )
        if status >= 400 and not option and _ITEM_HAS_OPTIONS_ERROR in _error_identifiers(body):
            status, body = await self.async_send_with_token(
                session,
                api_keys,
                f"{self.api_address}/buy/browse/v1/item/get_items_by_item_group",
                params={"item_group_id": listing},
                headers=headers,
            )
        self.raise_for_status(status, body)
        return body

    def raise_for_status(self, status: int, body: str) -> None:
        """eBay reports a listing that does not exist or has ended with status 400 or 404."""
        if status in (400, 404):
            status = 404
        super().raise_for_status(status, body)

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read one listing, or the lowest priced option of a listing with several."""
        response = load_json(html, self.display_name)
        if not isinstance(response, dict):
            raise ProductPageParseError("The eBay API response is not a listing")
        if "items" in response:
            listings = [listing for listing in response["items"] if isinstance(listing, dict)]
        elif "itemId" in response:
            listings = [response]
        else:
            raise ProductPageParseError("The eBay API response is not a listing")
        if not listings:
            raise ProductPageParseError("The eBay API listed no options for this listing")

        readings = [_read_listing(listing) for listing in listings]
        # Prefer options that can be bought, then the cheapest of those.
        priced = [reading for reading in readings if reading.price is not None]
        in_stock = [reading for reading in priced if reading.available]
        candidates = in_stock or priced
        if not candidates:
            return ProductInformation(
                price=None,
                currency=self.get_locale(locale_code).currency,
                available=False,
                product_name=readings[0].product_name,
            )
        return min(candidates, key=lambda reading: reading.price or 0.0)


def _read_condition(condition_identifier: Any) -> ItemCondition | None:
    """Translate eBay's ``conditionId``, which is the same in every language."""
    try:
        number = int(condition_identifier)
    except (TypeError, ValueError):
        return None
    if number == 1000:
        return ItemCondition.NEW
    if 1000 < number < 2000:  # "New other" and "new with imperfections".
        return ItemCondition.OPEN_BOX
    if 2000 <= number < 2750:
        return ItemCondition.REFURBISHED
    if 2750 <= number < 7000:  # From "like new" down to "acceptable".
        return ItemCondition.USED
    return ItemCondition.DAMAGED if number == 7000 else None  # "For parts or not working".


def _read_delivery_cost(shipping_options: Any, currency: str | None) -> float | None:
    """Return the lowest stated delivery cost.

    Costs that eBay calculates from the buyer's address are not stated.
    """
    costs: list[float] = []
    for option in shipping_options if isinstance(shipping_options, list) else []:
        shipping_cost = option.get("shippingCost") if isinstance(option, dict) else None
        if not isinstance(shipping_cost, dict) or shipping_cost.get("currency") != currency:
            continue
        cost = parse_amount(shipping_cost.get("value"))
        if cost is not None:
            costs.append(cost)
    return min(costs) if costs else None


def _read_listing(listing: dict[str, Any]) -> ProductInformation:
    """Read price, stock, title and offer details from one listing in an API response."""
    price_information = listing.get("price") or listing.get("currentBidPrice") or {}
    price = parse_amount(price_information.get("value"))
    statuses = [
        availability.get("estimatedAvailabilityStatus")
        for availability in listing.get("estimatedAvailabilities") or []
        if isinstance(availability, dict)
    ]
    available = any(status in _IN_STOCK_STATUSES for status in statuses) if statuses else price is not None
    title = listing.get("title")
    return ProductInformation(
        price=price,
        currency=price_information.get("currency"),
        available=available and price is not None,
        product_name=html_entities.unescape(title) if isinstance(title, str) else None,
        image_url=(listing.get("image") or {}).get("imageUrl"),
        seller=(listing.get("seller") or {}).get("username"),
        condition=_read_condition(listing.get("conditionId")),
        delivery_cost=_read_delivery_cost(listing.get("shippingOptions"), price_information.get("currency")),
    )


def _error_identifiers(body: str) -> set[int]:
    """Return the ``errorId`` of every error in an eBay error response."""
    try:
        errors = json.loads(body).get("errors") or []
    except (ValueError, AttributeError):
        return set()
    return {error["errorId"] for error in errors if isinstance(error, dict) and isinstance(error.get("errorId"), int)}
