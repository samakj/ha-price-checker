"""Euronics retailer.

Items are identified by the number at the end of the product address,
for example ``262009363`` in
``https://www.euronics.it/gaming/playstation-5/giochi-sony-ps5/.../262009363.html``.
``https://www.euronics.it/262009363.html`` redirects to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class EuronicsRetailer(StructuredDataRetailer):
    """Euronics in Italy."""

    name = "euronics"
    display_name = "Euronics"
    item_identifier_description = "The number before '.html' at the end of the product address, for example 262009363."
    locales = {
        LocaleCode.ITALY: RetailerLocale(LocaleCode.ITALY, "www.euronics.it", Currency.EURO, "it-IT,it;q=0.9,en;q=0.8")
    }
    item_identifier_pattern = re.compile(r"/(\d{6,})\.html(?:[?#]|$)")
    item_path_template = "/{item_identifier}.html"
