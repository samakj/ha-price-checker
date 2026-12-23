"""Best Buy retailer, read through Best Buy's Products API (needs an API key).

Best Buy's product pages do not load for plain requests, but its Products
API returns any product's price. The user signs up on Best Buy's developer
site and enters the API key.

Items are identified by the SKU, a number of about 7 digits. Product
addresses come in two forms, both supported:

* ``https://www.bestbuy.com/site/apple-airpods-4/6447384.p?skuId=6447384``
* ``https://www.bestbuy.com/product/apple-airpods-4-white/JJGCQ83JQ5/sku/6447384``
"""

from __future__ import annotations

import re

import aiohttp

from ..api_base import ApiError, ApiKeyField, ApiKeys, ApiKeysRejectedError, ApiRetailer, load_json, parse_amount
from ..base import (
    Currency,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    RetailerLocale,
    parse_condition,
)

_SKU_PATTERNS = (
    re.compile(r"[?&]skuId=(\d+)"),
    re.compile(r"/sku/(\d+)(?:[/?#]|$)"),
    re.compile(r"^/site/(?:[^/?#]+/)?(\d+)\.p(?:[?#]|$)"),
)

_FIELDS = "sku,name,salePrice,regularPrice,onlineAvailability,orderable,image,condition,shippingCost,freeShipping"


class BestBuyRetailer(ApiRetailer):
    """Best Buy in the United States, through the Products API."""

    name = "best_buy"
    display_name = "Best Buy"
    item_identifier_description = (
        "The SKU: the number after 'skuId=' or '/sku/' in the product address, for example 6447384."
    )
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.bestbuy.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }

    api_key_fields = (ApiKeyField("api_key", secret=True),)
    api_key_instructions = "Sign up at developer.bestbuy.com and enter the API key shown on your account page."

    #: A plain attribute, so tests can point an instance at a local server.
    api_address = "https://api.bestbuy.com"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return a product address that Best Buy redirects to the full one."""
        return f"https://{self.get_locale(locale_code).host_name}/site/{item_identifier}.p?skuId={item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Read the SKU from either form of product address."""
        for pattern in _SKU_PATTERNS:
            match = pattern.search(path)
            if match:
                return match.group(1)
        return None

    async def async_fetch_product_data(
        self, session: aiohttp.ClientSession, api_keys: ApiKeys, locale_code: LocaleCode, item_identifier: str
    ) -> str:
        """Ask for one product by SKU."""
        status, body = await self.async_send(
            session,
            "GET",
            f"{self.api_address}/v1/products/{item_identifier}.json",
            params={"apiKey": api_keys["api_key"], "show": _FIELDS},
        )
        self.raise_for_status(status, body)
        return body

    async def async_validate_api_keys(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> None:
        """Ask for one product of any kind."""
        status, body = await self.async_send(
            session,
            "GET",
            f"{self.api_address}/v1/products",
            params={"apiKey": api_keys["api_key"], "format": "json", "pageSize": "1", "show": "sku"},
        )
        self.raise_for_status(status, body)

    def raise_for_status(self, status: int, body: str) -> None:
        """Best Buy answers 403 both for a bad key and for a key over its quota."""
        if status == 403 and "quota" in body.lower():
            raise ApiError("The Best Buy API key is over its request quota; the next check will try again")
        if status in (401, 403):
            raise ApiKeysRejectedError("The Best Buy API rejected the API key", field="api_key")
        if status == 400:
            status = 404  # A SKU in the wrong format.
        super().raise_for_status(status, body)

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read price, stock and name from a product."""
        product = load_json(html, self.display_name)
        if not isinstance(product, dict) or "sku" not in product:
            raise ProductPageParseError("The Best Buy API response is not a product")
        price = parse_amount(product.get("salePrice"))
        if price is None:
            price = parse_amount(product.get("regularPrice"))
        online_availability = product.get("onlineAvailability")
        if isinstance(online_availability, bool):
            available = online_availability
        else:
            available = product.get("orderable") == "Available"
        name = product.get("name")
        return ProductInformation(
            price=price,
            currency=self.get_locale(locale_code).currency,
            available=available and price is not None,
            product_name=name if isinstance(name, str) else None,
            image_url=self.resolve_image_url(product.get("image"), locale_code),
            condition=parse_condition(product.get("condition")),
            delivery_cost=0.0 if product.get("freeShipping") is True else parse_amount(product.get("shippingCost")),
        )
