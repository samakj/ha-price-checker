"""Morrisons retailer.

Items are identified by the number at the end of the product address,
for example ``108305527`` in
``https://groceries.morrisons.com/products/morrisons-carrots-1kg/108305527``.
Morrisons redirects ``/products/<any word>/<number>`` to the full address.
It runs on the same platform as Ocado.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class MorrisonsRetailer(StructuredDataRetailer):
    """Morrisons groceries in the United Kingdom."""

    name = "morrisons"
    display_name = "Morrisons"
    item_identifier_description = "The number at the end of the product address, for example 108305527."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "groceries.morrisons.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/products/(?:[^/?#]+/)?(\d{5,})(?:[/?#]|$)")
    item_path_template = "/products/item/{item_identifier}"
