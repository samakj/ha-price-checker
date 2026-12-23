"""Coolblue retailer.

Items are identified by the number after ``/product/``, for example
``952749`` in ``https://www.coolblue.nl/product/952749/philips-27e1n1900ae-00.html``.
``https://www.coolblue.nl/product/952749`` redirects to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class CoolblueRetailer(StructuredDataRetailer):
    """Coolblue in the Netherlands."""

    name = "coolblue"
    display_name = "Coolblue"
    item_identifier_description = "The number after '/product/' in the product address, for example 952749."
    locales = {
        LocaleCode.NETHERLANDS: RetailerLocale(
            LocaleCode.NETHERLANDS, "www.coolblue.nl", Currency.EURO, "nl-NL,nl;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"/product/(\d+)(?:[/?#]|$)")
    item_path_template = "/product/{item_identifier}"
