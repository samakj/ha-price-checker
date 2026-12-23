"""Zalando retailer.

Items are identified by the end of the product address before ``.html``,
for example
``nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11``
in ``https://www.zalando.de/nike-performance-...-n1244d06l-a11.html``.
Zalando does not serve the product without its name, so the name is part
of the identifier. Sizes share one item; the lowest price is used.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ZalandoRetailer(StructuredDataRetailer):
    """Zalando in Germany."""

    name = "zalando"
    display_name = "Zalando"
    item_identifier_description = (
        "The end of the product address before '.html', for example "
        "nike-performance-everyday-cush-crew-3-pack-sportsocken-whiteblack-n1244d06l-a11. "
        "Pasting the address is easiest."
    )
    locales = {
        LocaleCode.GERMANY: RetailerLocale(
            LocaleCode.GERMANY, "www.zalando.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"^/([a-z0-9-]+-[a-z0-9]{9}-[a-z0-9]{3})\.html", re.IGNORECASE)
    item_path_template = "/{item_identifier}.html"
