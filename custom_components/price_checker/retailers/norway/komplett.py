"""Komplett retailer.

Items are identified by the number after ``/product/``, for example
``1328175`` in
``https://www.komplett.no/product/1328175/gaming/gaming-utstyr/gamingheadset/steelseries-arctis-nova-7-...``.
``https://www.komplett.no/product/1328175`` redirects to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class KomplettRetailer(StructuredDataRetailer):
    """Komplett in Norway."""

    name = "komplett"
    display_name = "Komplett"
    item_identifier_description = "The number after '/product/' in the product address, for example 1328175."
    locales = {
        LocaleCode.NORWAY: RetailerLocale(
            LocaleCode.NORWAY, "www.komplett.no", Currency.NORWEGIAN_KRONE, "nb-NO,nb;q=0.9,no;q=0.8,en;q=0.7"
        )
    }
    item_identifier_pattern = re.compile(r"/product/(\d+)(?:[/?#]|$)")
    item_path_template = "/product/{item_identifier}"
