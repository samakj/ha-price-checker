"""Ocado retailer.

Items are identified by the number at the end of the product address,
for example ``699483011`` in
``https://www.ocado.com/products/m-s-8-mini-lamb-shish-kebabs/699483011``.
Ocado redirects ``/products/<any word>/<number>`` to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class OcadoRetailer(StructuredDataRetailer):
    """Ocado in the United Kingdom."""

    name = "ocado"
    display_name = "Ocado"
    item_identifier_description = "The number at the end of the product address, for example 699483011."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.ocado.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/products/(?:[^/?#]+/)?(\d{5,})(?:[/?#]|$)")
    item_path_template = "/products/item/{item_identifier}"
