"""Tchibo retailer.

Items are identified by the number after ``/products/``, for example
``129457247355`` in
``https://www.tchibo.de/products/129457247355/grobstrickpullover?article_id=166944378192``.
``https://www.tchibo.de/products/129457247355`` serves the product. The
``article_id`` (a size or colour) is not kept.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class TchiboRetailer(StructuredDataRetailer):
    """Tchibo in Germany."""

    name = "tchibo"
    display_name = "Tchibo"
    item_identifier_description = "The number after '/products/' in the product address, for example 129457247355."
    locales = {
        LocaleCode.GERMANY: RetailerLocale(
            LocaleCode.GERMANY, "www.tchibo.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"/products/(\d{6,})(?:[/?#]|$)")
    item_path_template = "/products/{item_identifier}"
