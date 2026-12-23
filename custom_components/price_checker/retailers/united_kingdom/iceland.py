"""Iceland retailer.

Items are identified by the number at the end of the product address,
for example ``6556`` in
``https://www.iceland.co.uk/p/birds-eye-2-crispy-tempura-battered-chicken-breast-steaks-170g/6556.html``.
Iceland serves the product at ``/p/<any word>/<number>.html``.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class IcelandRetailer(StructuredDataRetailer):
    """Iceland Foods in the United Kingdom."""

    name = "iceland"
    display_name = "Iceland"
    item_identifier_description = "The number before '.html' at the end of the product address, for example 6556."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.iceland.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/(?:[^/?#]+/)?(\d+)\.html")
    item_path_template = "/p/item/{item_identifier}.html"
