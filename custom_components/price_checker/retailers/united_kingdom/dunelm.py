"""Dunelm retailer.

Items are identified by the number at the end of the product address,
for example ``1000295925`` in
``https://www.dunelm.com/product/pack-of-6-bows-stripes-luxury-christmas-crackers-1000295925``.
Dunelm serves the product at ``/product/<any word>-<number>``. A
``defaultSkuId`` in the address (a size or colour) is not kept: the price
is the lowest across the product's options.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class DunelmRetailer(StructuredDataRetailer):
    """Dunelm in the United Kingdom."""

    name = "dunelm"
    display_name = "Dunelm"
    item_identifier_description = "The number at the end of the product address, for example 1000295925."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.dunelm.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/product/(?:[^/?#]*-)?(\d{6,})(?:[/?#]|$)")
    item_path_template = "/product/item-{item_identifier}"
