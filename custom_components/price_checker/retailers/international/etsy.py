"""Etsy retailer, read through Etsy's Open API v3 (needs API keys).

Etsy blocks plain page requests, but its Open API returns any active
listing's price. The user creates an app on Etsy's developer site and enters
its keystring and shared secret. Etsy has required both on every request
since February 2026, sent as ``keystring:shared secret`` in the
``x-api-key`` header.

Items are identified by the number after ``/listing/``, for example
``1234567890`` in ``https://www.etsy.com/listing/1234567890/handmade-mug``.
Etsy has one site for every country (``/uk/listing/...`` and so on are the
same listing), so there is one locale. Prices come in the seller's currency.
Listings with options (sizes, colours) report their starting price.
"""

from __future__ import annotations

import html as html_entities
import re

import aiohttp

from ..api_base import ApiKeyField, ApiKeys, ApiRetailer, load_json, parse_amount
from ..base import Currency, LocaleCode, ProductInformation, ProductPageParseError, RetailerLocale

_LISTING_PATTERN = re.compile(r"^(?:/[a-z]{2}(?:-[a-z]{2})?)?/listing/(\d+)(?:[/?#]|$)", re.IGNORECASE)


class EtsyRetailer(ApiRetailer):
    """Etsy, through the Open API v3."""

    name = "etsy"
    display_name = "Etsy"
    item_identifier_description = "The number after '/listing/' in the listing address, for example 1234567890."
    locales = {
        LocaleCode.GLOBAL: RetailerLocale(
            LocaleCode.GLOBAL, "www.etsy.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }

    api_key_fields = (ApiKeyField("api_key", secret=False), ApiKeyField("shared_secret", secret=True))
    api_key_instructions = (
        "Sign in at etsy.com/developers, create an app under Your Apps, and enter its keystring as the "
        "API key and its shared secret. Etsy may review a new app before its keys work."
    )

    #: A plain attribute, so tests can point an instance at a local server.
    api_address = "https://openapi.etsy.com"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return the listing address."""
        return f"https://{self.get_locale(locale_code).host_name}/listing/{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Read the listing number, with or without a country prefix such as ``/uk``."""
        match = _LISTING_PATTERN.match(path)
        return match.group(1) if match else None

    def _headers(self, api_keys: ApiKeys) -> dict[str, str]:
        return {"x-api-key": f"{api_keys['api_key']}:{api_keys['shared_secret']}", "Accept": "application/json"}

    async def async_fetch_product_data(
        self, session: aiohttp.ClientSession, api_keys: ApiKeys, locale_code: LocaleCode, item_identifier: str
    ) -> str:
        """Ask for one listing."""
        status, body = await self.async_send(
            session,
            "GET",
            f"{self.api_address}/v3/application/listings/{item_identifier}",
            headers=self._headers(api_keys),
            params={"includes": "Images,Shop"},
        )
        self.raise_for_status(status, body)
        return body

    async def async_validate_api_keys(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> None:
        """Etsy's ping address answers only to valid keys."""
        status, body = await self.async_send(
            session, "GET", f"{self.api_address}/v3/application/openapi-ping", headers=self._headers(api_keys)
        )
        self.raise_for_status(status, body)

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read price, stock, title, picture and shop name from a listing.

        Etsy does not state a condition, and its delivery cost depends on the
        buyer's country, which its one storefront does not tell us.
        """
        listing = load_json(html, self.display_name)
        if not isinstance(listing, dict) or "listing_id" not in listing:
            raise ProductPageParseError("The Etsy API response is not a listing")

        price_information = listing.get("price") or {}
        amount = parse_amount(price_information.get("amount"))
        divisor = parse_amount(price_information.get("divisor"))
        price = amount / divisor if amount is not None and divisor else None

        quantity = listing.get("quantity")
        available = (
            price is not None and listing.get("state") == "active" and (not isinstance(quantity, int) or quantity > 0)
        )
        title = listing.get("title")
        images = [image for image in listing.get("images") or [] if isinstance(image, dict)]
        return ProductInformation(
            price=price,
            currency=price_information.get("currency_code") or self.get_locale(locale_code).currency,
            available=available,
            product_name=html_entities.unescape(title) if isinstance(title, str) else None,
            image_url=images[0].get("url_570xN") if images else None,
            seller=(listing.get("shop") or {}).get("shop_name"),
        )
