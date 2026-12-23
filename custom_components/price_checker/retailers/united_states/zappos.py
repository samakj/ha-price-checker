"""Zappos retailer.

Items are identified by the number after ``/product/``, for example
``7839419`` in
``https://www.zappos.com/p/womens-ugg-ansley-light-grey-ii/product/7839419/color/888790``.
``https://www.zappos.com/product/7839419`` redirects to the product.

The colour in the address is not kept: the price is the lowest across
all colours and sizes.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ZapposRetailer(StructuredDataRetailer):
    """Zappos in the United States."""

    name = "zappos"
    display_name = "Zappos"
    item_identifier_description = "The number after '/product/' in the product address, for example 7839419."
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.zappos.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/product/(\d+)(?:[/?#]|$)")
    item_path_template = "/product/{item_identifier}"
