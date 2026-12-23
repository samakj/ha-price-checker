"""Kroger retailer, read through Kroger's Products API (needs API keys).

Kroger blocks plain page requests, but its public Products API returns
prices. Prices differ from store to store, so besides the client ID and
client secret the user enters the location ID of their store. The API
allows 10,000 product requests a day.

Items are identified by the 13 digit product number at the end of the
address, for example ``0001111041700`` in
``https://www.kroger.com/p/kroger-2-reduced-fat-milk/0001111041700``.
"""

from __future__ import annotations

import re
from typing import Any

import aiohttp

from ..api_base import (
    ApiKeyField,
    ApiKeys,
    ApiKeysRejectedError,
    ClientCredentialsApiRetailer,
    load_json,
    parse_amount,
)
from ..base import Currency, LocaleCode, ProductInformation, ProductPageParseError, RetailerLocale

_PRODUCT_PATTERN = re.compile(r"^/p/[^/?#]+/(\d{13})(?:[/?#]|$)")

_OUT_OF_STOCK_LEVELS = frozenset({"TEMPORARILY_OUT_OF_STOCK"})


class KrogerRetailer(ClientCredentialsApiRetailer):
    """Kroger in the United States, through the Products API."""

    name = "kroger"
    display_name = "Kroger"
    item_identifier_description = "The 13 digit number at the end of the product address, for example 0001111041700."
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.kroger.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }

    api_key_fields = (
        ApiKeyField("client_id", secret=False),
        ApiKeyField("client_secret", secret=True),
        ApiKeyField("location_id", secret=False),
    )
    api_key_instructions = (
        "Create a free account at developer.kroger.com and register a Production application with the "
        "Products permission. Enter its client ID and client secret. Prices differ between stores, so "
        "also enter your store's 8 character location ID: the last two parts of the store's page "
        "address on kroger.com joined together, so .../014/00330 is 01400330."
    )

    api_address = "https://api.kroger.com"
    token_path = "/v1/connect/oauth2/token"
    token_scope = "product.compact"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return the product address; Kroger ignores the name part of it."""
        return f"https://{self.get_locale(locale_code).host_name}/p/item/{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Read the product number at the end of the address."""
        match = _PRODUCT_PATTERN.match(path)
        return match.group(1) if match else None

    async def async_fetch_product_data(
        self, session: aiohttp.ClientSession, api_keys: ApiKeys, locale_code: LocaleCode, item_identifier: str
    ) -> str:
        """Ask for one product at the user's store."""
        status, body = await self.async_send_with_token(
            session,
            api_keys,
            f"{self.api_address}/v1/products/{item_identifier}",
            params={"filter.locationId": api_keys["location_id"]},
        )
        if status == 400:
            raise ApiKeysRejectedError("The Kroger API rejected the store location ID", field="location_id")
        self.raise_for_status(status, body)
        return body

    async def async_validate_api_keys(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> None:
        """Check the client ID and secret, then the store, with one product search."""
        await super().async_validate_api_keys(session, api_keys)
        status, body = await self.async_send_with_token(
            session,
            api_keys,
            f"{self.api_address}/v1/products",
            params={"filter.term": "milk", "filter.locationId": api_keys["location_id"], "filter.limit": "1"},
        )
        if status == 400:
            raise ApiKeysRejectedError("The Kroger API rejected the store location ID", field="location_id")
        self.raise_for_status(status, body)

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read the store's price (the promotional one when lower), stock and name."""
        response = load_json(html, self.display_name)
        product = response.get("data") if isinstance(response, dict) else None
        if not isinstance(product, dict) or "productId" not in product:
            raise ProductPageParseError("The Kroger API response is not a product")

        items = [item for item in product.get("items") or [] if isinstance(item, dict)]
        item: dict[str, Any] = items[0] if items else {}
        price_information = item.get("price") or {}
        regular = parse_amount(price_information.get("regular")) or None
        promotional = parse_amount(price_information.get("promo")) or None
        price = promotional if promotional is not None and (regular is None or promotional < regular) else regular

        stock_level = (item.get("inventory") or {}).get("stockLevel")
        available = price is not None and stock_level not in _OUT_OF_STOCK_LEVELS
        name = product.get("description")
        return ProductInformation(
            price=price,
            currency=self.get_locale(locale_code).currency,
            available=available,
            product_name=name if isinstance(name, str) else None,
            image_url=_find_image(product.get("images")),
        )


def _find_image(images: Any) -> str | None:
    """Return the largest picture of the front of the product, or of any side."""
    pictures = [image for image in images or [] if isinstance(image, dict)]
    pictures.sort(key=lambda image: image.get("perspective") != "front")
    for picture in pictures:
        addresses = {size.get("size"): size.get("url") for size in picture.get("sizes") or [] if isinstance(size, dict)}
        for size_name in ("xlarge", "large", "medium", "small", "thumbnail"):
            if addresses.get(size_name):
                return str(addresses[size_name])
    return None
