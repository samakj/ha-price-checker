"""Sainsbury's retailer.

Items are identified by the name at the end of the product address,
for example ``sainsburys-standard-large-turkey-6-7-99kg`` in
``https://www.sainsburys.co.uk/groceries/product/sainsburys-standard-large-turkey-6-7-99kg``.
Sainsbury's product addresses have no number. The older ``/gol-ui/product/``
addresses redirect to ``/groceries/product/`` and are recognised too.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class SainsburysRetailer(StructuredDataRetailer):
    """Sainsbury's groceries in the United Kingdom."""

    name = "sainsburys"
    display_name = "Sainsbury's"
    item_identifier_description = (
        "The name at the end of the product address, for example sainsburys-standard-large-turkey-6-7-99kg."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.sainsburys.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/(?:groceries|gol-ui)/product/([a-z0-9-]+)/?(?:[?#]|$)", re.IGNORECASE)
    item_path_template = "/groceries/product/{item_identifier}"
