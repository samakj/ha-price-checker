"""Unieuro retailer.

Items are identified by the code after ``pid`` at the end of the product
address, for example ``APLMHFA4TA`` in
``https://www.unieuro.it/online/MacBook/MacBook-Neo-13A18-Pro-chip-...-Argento-pidAPLMHFA4TA``.
Unieuro redirects ``/online/<any word>-pid<code>`` to the full address.

Unieuro pages have no schema.org product data. The price is read from the
visible ``<span class="current-price">`` and the name from the ``<h1>``.
Stock comes from the product data the page embeds for its own scripts:
``"stockLevelStatus":"inStock"`` and ``"purchasable":true``.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..base import (
    Currency,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
    RetailerLocale,
    parse_price_text,
    read_open_graph_image,
)

_ITEM_IDENTIFIER_PATTERN = re.compile(r"-pid([A-Za-z0-9]+)(?:[/?#]|$)")
_STOCK_STATUS_PATTERN = re.compile(r'"stockLevelStatus"\s*:\s*"(\w+)"')
_PURCHASABLE_PATTERN = re.compile(r'"purchasable"\s*:\s*(true|false)')

#: ``stockLevelStatus`` values that mean the item can be ordered.
_IN_STOCK_STATUSES = ("inStock", "lowStock")


class UnieuroRetailer(Retailer):
    """Unieuro in Italy."""

    name = "unieuro"
    display_name = "Unieuro"
    item_identifier_description = "The code after 'pid' at the end of the product address, for example APLMHFA4TA."
    locales = {
        LocaleCode.ITALY: RetailerLocale(LocaleCode.ITALY, "www.unieuro.it", Currency.EURO, "it-IT,it;q=0.9,en;q=0.8")
    }

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """``https://www.unieuro.it/online/item-pid<code>``, which redirects to the product."""
        return f"https://{self.get_locale(locale_code).host_name}/online/item-pid{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Find the code after ``-pid``."""
        match = _ITEM_IDENTIFIER_PATTERN.search(path)
        return match.group(1).upper() if match else None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read the visible price and the embedded stock status."""
        soup = BeautifulSoup(html, "html.parser")
        price_element = soup.select_one("span.current-price")
        heading = soup.select_one("h1")
        if price_element is None and heading is None:
            raise ProductPageParseError("Page does not look like a Unieuro product page")

        price = parse_price_text(price_element.get_text(" ", strip=True)) if price_element else None
        stock_status = _STOCK_STATUS_PATTERN.search(html)
        purchasable = _PURCHASABLE_PATTERN.search(html)
        available = (
            price is not None
            and stock_status is not None
            and stock_status.group(1) in _IN_STOCK_STATUSES
            and (purchasable is None or purchasable.group(1) == "true")
        )
        return ProductInformation(
            price=price,
            currency=self.get_locale(locale_code).currency,
            available=available,
            product_name=heading.get_text(" ", strip=True) if heading else None,
            image_url=self.resolve_image_url(read_open_graph_image(soup), locale_code),
        )
