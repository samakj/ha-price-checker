"""Waitrose retailer.

Items are identified by the three numbers at the end of the product
address, for example ``938203-836517-836518`` in
``https://www.waitrose.com/ecom/products/no1-8-mini-british-beef-burgers/938203-836517-836518``.
Waitrose redirects ``/ecom/products/<any word>/<numbers>`` to the full
address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class WaitroseRetailer(StructuredDataRetailer):
    """Waitrose in the United Kingdom."""

    name = "waitrose"
    display_name = "Waitrose"
    item_identifier_description = (
        "The three numbers at the end of the product address, for example 938203-836517-836518."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.waitrose.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/ecom/products/(?:[^/?#]+/)?(\d+-\d+-\d+)(?:[/?#]|$)")
    item_path_template = "/ecom/products/item/{item_identifier}"
