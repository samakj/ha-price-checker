"""Marks & Spencer retailer.

Items are identified by the code after ``/p/`` in the product address, for
example ``fdp60760721`` in
``https://www.marksandspencer.com/completely-choctastic-cupcake-selection-serves-12-/p/fdp60760721``.
Food codes start with ``fdp``, clothing and home codes with other letters.

Marks & Spencer redirects any ``/<word>/p/<code>`` path to the full product
address, so items are requested as ``/item/p/<code>``. Prices come from the
page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class MarksAndSpencerRetailer(StructuredDataRetailer):
    """Marks & Spencer in the United Kingdom."""

    name = "marks_and_spencer"
    display_name = "Marks & Spencer"
    item_identifier_description = "The code after '/p/' in the product address, for example fdp60760721."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.marksandspencer.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/([a-z]*\d{5,})(?:[/?#]|$)", re.IGNORECASE)
    item_path_template = "/item/p/{item_identifier}"
