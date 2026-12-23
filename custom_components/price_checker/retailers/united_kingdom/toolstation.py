"""Toolstation retailer.

Items are identified by the code after ``p`` at the end of the product
address, for example ``AC915`` in
``https://www.toolstation.com/dewalt-dck344m2t-gb-18v-xr-brushless-cordless-3-piece-kit/pAC915``.
Toolstation redirects ``/<any word>/p<code>`` to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ToolstationRetailer(StructuredDataRetailer):
    """Toolstation in the United Kingdom."""

    name = "toolstation"
    display_name = "Toolstation"
    item_identifier_description = "The code after '/p' at the end of the product address, for example AC915."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.toolstation.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/[^/?#]+/p([A-Za-z]{0,4}\d{2,})(?:[/?#]|$)")
    item_path_template = "/item/p{item_identifier}"
