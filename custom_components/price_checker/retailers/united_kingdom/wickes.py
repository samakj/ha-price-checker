"""Wickes retailer.

Items are identified by the number after ``/p/`` in the product address, for
example ``489502`` in
``https://www.wickes.co.uk/Drayton-Wiser-2nd-Generation-Thermostat-Kit-1/p/489502``.
``https://www.wickes.co.uk/p/489502`` redirects to the full address.
Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class WickesRetailer(StructuredDataRetailer):
    """Wickes in the United Kingdom."""

    name = "wickes"
    display_name = "Wickes"
    item_identifier_description = "The number after '/p/' in the product address, for example 489502."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.wickes.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/(\d+)(?:[/?#]|$)")
    item_path_template = "/p/{item_identifier}"
