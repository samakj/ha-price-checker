"""OBI retailer.

Items are identified by the number after ``/p/``, for example ``8200735``
in ``https://www.obi.de/p/8200735/kuenstlicher-weihnachtsbaum-nagano-...``.
``https://www.obi.de/p/8200735`` redirects to the full address.

OBI lists every size of a product as a variant with its own price; the
variant with this item number is used.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ObiRetailer(StructuredDataRetailer):
    """OBI in Germany."""

    name = "obi"
    display_name = "OBI"
    item_identifier_description = "The number after '/p/' in the product address, for example 8200735."
    locales = {
        LocaleCode.GERMANY: RetailerLocale(LocaleCode.GERMANY, "www.obi.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8")
    }
    item_identifier_pattern = re.compile(r"/p/(\d+)(?:[/?#]|$)")
    item_path_template = "/p/{item_identifier}"
