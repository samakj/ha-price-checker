"""Thomann retailer.

Items are identified by the name at the end of the product address,
for example ``alesis_nitro_max_kit`` in
``https://www.thomann.de/de/alesis_nitro_max_kit.htm``. Thomann's pages
use schema.org microdata rather than JSON linked data.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ThomannRetailer(StructuredDataRetailer):
    """Thomann in Germany."""

    name = "thomann"
    display_name = "Thomann"
    item_identifier_description = (
        "The name at the end of the product address, before '.htm', for example alesis_nitro_max_kit."
    )
    locales = {
        LocaleCode.GERMANY: RetailerLocale(
            LocaleCode.GERMANY, "www.thomann.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"^/de/([a-z0-9_]+)\.htm(?:[?#]|$)", re.IGNORECASE)
    item_path_template = "/de/{item_identifier}.htm"
