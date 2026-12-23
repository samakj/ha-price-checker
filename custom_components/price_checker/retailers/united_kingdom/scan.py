"""Scan retailer.

Items are identified by the name at the end of the product address, for
example
``asus-rog-astral-nvidia-geforce-rtx-5090-gaming-oc-32gb-gddr7-ray-tracing-graphics-card-21760-core-26``
in ``https://www.scan.co.uk/products/asus-rog-astral-...-21760-core-26``.
Scan does not serve a product from its number alone, so the name is the
identifier. PC configurator pages (``/3xs/configurator/...``) are not
recognised.

Prices come from the page's schema.org microdata (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ScanRetailer(StructuredDataRetailer):
    """Scan Computers in the United Kingdom."""

    name = "scan"
    display_name = "Scan"
    item_identifier_description = (
        "The name at the end of the product address, after '/products/'. Pasting the address is easiest."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.scan.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"^/products/([a-z0-9-]+)/?(?:[?#]|$)", re.IGNORECASE)
    item_path_template = "/products/{item_identifier}"
