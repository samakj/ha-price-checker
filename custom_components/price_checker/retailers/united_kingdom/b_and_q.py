"""B&Q retailer.

Items are identified by the barcode number before ``_BQ.prd`` in the product
address, for example ``5055999261715`` in
``https://www.diy.com/departments/gallery-cream-green-forest-trees-.../5055999261715_BQ.prd``.
``https://www.diy.com/departments/5055999261715_BQ.prd`` redirects to the
full address. Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class BAndQRetailer(StructuredDataRetailer):
    """B&Q (diy.com) in the United Kingdom."""

    name = "b_and_q"
    display_name = "B&Q"
    item_identifier_description = (
        "The number before '_BQ.prd' at the end of the product address, for example 5055999261715."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.diy.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/(\d{6,})_BQ\.prd", re.IGNORECASE)
    item_path_template = "/departments/{item_identifier}_BQ.prd"
