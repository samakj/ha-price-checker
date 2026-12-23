"""Aldi retailer.

Items are identified by the long number at the end of the product address,
for example ``000000000000227567`` in
``https://www.aldi.co.uk/product/the-fishmonger-tuna-chunks-in-spring-water-000000000000227567``.
``https://www.aldi.co.uk/product/000000000000227567`` redirects to the full
address. Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class AldiRetailer(StructuredDataRetailer):
    """Aldi in the United Kingdom."""

    name = "aldi"
    display_name = "Aldi"
    item_identifier_description = "The long number at the end of the product address, for example 000000000000227567."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.aldi.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/product/(?:[^/?#]*-)?(\d{6,})(?:[/?#]|$)")
    item_path_template = "/product/{item_identifier}"
