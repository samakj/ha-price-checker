"""Ulta Beauty retailer.

Items are identified by the code at the end of the product address,
for example ``pimprod2060498`` in
``https://www.ulta.com/p/le-parfum-eau-de-parfum-pimprod2060498?sku=2660463``.
Ulta redirects ``/p/<any word>-<code>`` to the full address.

A product can come in several sizes (the ``sku`` in the address); the
lowest price among them is used.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class UltaRetailer(StructuredDataRetailer):
    """Ulta Beauty in the United States."""

    name = "ulta"
    display_name = "Ulta Beauty"
    item_identifier_description = "The code at the end of the product address, for example pimprod2060498."
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.ulta.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/(?:[^/?#]*-)?((?:pimprod|xlsImpprod)\d+)", re.IGNORECASE)
    item_path_template = "/p/item-{item_identifier}"
