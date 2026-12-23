"""Staples retailer.

Items are identified by the code after ``product_``, for example
``24610579`` in
``https://www.staples.com/tru-red-brightwell-productivity-led-desk-lamp-white-tr62804/product_24610579``.
``https://www.staples.com/product_24610579`` redirects to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class StaplesRetailer(StructuredDataRetailer):
    """Staples in the United States."""

    name = "staples"
    display_name = "Staples"
    item_identifier_description = "The code after 'product_' at the end of the product address, for example 24610579."
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.staples.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/product_([A-Za-z0-9]+)(?:[/?#]|$)")
    item_path_template = "/product_{item_identifier}"
