"""John Lewis retailer.

Items are identified by the number after ``p`` at the end of the product
address, for example ``113381222`` in
``https://www.johnlewis.com/sage-barista-touch-impress-.../brushed-stainless-steel/p113381222``.

John Lewis redirects any ``/<word>/p<number>`` path to the full product
address, so items are requested as ``/item/p<number>``. Prices come from the
page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class JohnLewisRetailer(StructuredDataRetailer):
    """John Lewis in the United Kingdom."""

    name = "john_lewis"
    display_name = "John Lewis"
    item_identifier_description = "The number after 'p' at the end of the product address, for example 113381222."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.johnlewis.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p(\d{5,})(?:[/?#]|$)")
    item_path_template = "/item/p{item_identifier}"
