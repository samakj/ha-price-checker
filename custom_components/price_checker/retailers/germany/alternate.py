"""Alternate retailer.

Items are identified by the number after ``/html/product/``, for example
``100081554`` in
``https://www.alternate.de/GIGABYTE/X870-GAMING-WIFI6-Mainboard/html/product/100081554``.
``https://www.alternate.de/html/product/100081554`` redirects to the full
address.

Alternate marks items it has to order in from its supplier ("Bestellt,
verfügbar in 3-7 Tagen") as out of stock in its product data, so those
items show as unavailable although they can be ordered.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class AlternateRetailer(StructuredDataRetailer):
    """Alternate in Germany."""

    name = "alternate"
    display_name = "Alternate"
    item_identifier_description = "The number after '/html/product/' in the product address, for example 100081554."
    locales = {
        LocaleCode.GERMANY: RetailerLocale(
            LocaleCode.GERMANY, "www.alternate.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"/html/product/(\d+)(?:[/?#]|$)")
    item_path_template = "/html/product/{item_identifier}"
