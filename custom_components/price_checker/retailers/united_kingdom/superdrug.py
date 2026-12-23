"""Superdrug retailer.

Items are identified by the number after ``/p/`` in the product address, for
example ``869924`` in
``https://www.superdrug.com/make-up/eye-makeup/mascara/rimmel-thrill-seeker-double-dare-mascara-black/p/869924``.
``https://www.superdrug.com/p/869924`` redirects to the full address.
Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class SuperdrugRetailer(StructuredDataRetailer):
    """Superdrug in the United Kingdom."""

    name = "superdrug"
    display_name = "Superdrug"
    item_identifier_description = "The number after '/p/' in the product address, for example 869924."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.superdrug.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/(\d+)(?:[/?#]|$)")
    item_path_template = "/p/{item_identifier}"
