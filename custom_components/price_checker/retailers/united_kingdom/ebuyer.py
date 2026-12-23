"""Ebuyer retailer.

Items are identified by the number at the end of the product address,
for example ``705541`` in
``https://www.ebuyer.com/pcspecialist-wraith-185-gaming-pc-...-4k-gaming-705541``.
Ebuyer serves the product at ``/<any word>-<number>``.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class EbuyerRetailer(StructuredDataRetailer):
    """Ebuyer in the United Kingdom."""

    name = "ebuyer"
    display_name = "Ebuyer"
    item_identifier_description = "The number at the end of the product address, for example 705541."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.ebuyer.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"^/(?:[^/?#]*-)?(\d{5,})(?:[/?#]|$)")
    item_path_template = "/item-{item_identifier}"
