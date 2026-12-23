"""ASOS retailer.

Items are identified by the number after ``/prd/`` in the product address,
for example ``211187620`` in
``https://www.asos.com/asos-design/asos-design-long-sleeve-denim-shirt-in-raw-indigo-herringbone/prd/211187620``.
``https://www.asos.com/prd/211187620`` redirects to the full address.

ASOS pages have no schema.org product data. Instead the page embeds ASOS's
own stock and price data for the product and the products it recommends,
as one JSON object per product starting ``{"productId":<number>,
"productPrice":...``. The object with the page's own product number gives
the price (``productPrice.current.value``), currency and ``isInStock``. The
product number comes from ``window.asos.pdp.config.product`` in the page,
so it is always the product shown, not a recommended one.

This depends on ASOS's own page format, so it is more likely to break than
the structured data other retailers use; ``last_error`` will say when it
does.
"""

from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from ..base import (
    Currency,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
    RetailerLocale,
    read_open_graph_image,
)

_ITEM_IDENTIFIER_PATTERN = re.compile(r"/prd/(\d+)(?:[/?#]|$)")
_PAGE_PRODUCT_PATTERN = re.compile(r"window\.asos\.pdp\.config\.product\s*=\s*\{\s*id:\s*(\d+)")


class AsosRetailer(Retailer):
    """ASOS in the United Kingdom."""

    name = "asos"
    display_name = "ASOS"
    item_identifier_description = "The number after '/prd/' in the product address, for example 211187620."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.asos.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """``https://www.asos.com/prd/<number>``, which redirects to the product."""
        return f"https://{self.get_locale(locale_code).host_name}/prd/{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Find the number after ``/prd/``."""
        match = _ITEM_IDENTIFIER_PATTERN.search(path)
        return match.group(1) if match else None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read the price object of the page's own product."""
        page_product = _PAGE_PRODUCT_PATTERN.search(html)
        product_number = page_product.group(1) if page_product else item_identifier
        if not product_number:
            raise ProductPageParseError("Page does not look like an ASOS product page")

        start = html.find(f'{{"productId":{product_number},"productPrice"')
        if start == -1:
            raise ProductPageParseError(f"The ASOS page has no price data for product {product_number}")
        try:
            product, _ = json.JSONDecoder().raw_decode(html, start)
        except ValueError as error:
            raise ProductPageParseError("The ASOS price data could not be read") from error

        product_price = product.get("productPrice") or {}
        price_value = (product_price.get("current") or {}).get("value")
        price = float(price_value) if isinstance(price_value, int | float) else None
        soup = BeautifulSoup(html, "html.parser")
        heading = soup.select_one("h1")
        return ProductInformation(
            price=price,
            currency=product_price.get("currency") or self.get_locale(locale_code).currency,
            available=price is not None and bool(product.get("isInStock")),
            product_name=heading.get_text(" ", strip=True) if heading else None,
            image_url=self.resolve_image_url(read_open_graph_image(soup), locale_code),
        )
