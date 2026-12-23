"""Halfords retailer.

Items are identified by the number before ``.html`` at the end of the
product address, for example ``190230`` in
``https://www.halfords.com/car-repairs/car-checks/free-car-check-190230.html``.
Tyres have a name ending in or containing a number instead, for example
``vectorallseason4`` in
``https://www.halfords.com/tyres/goodyear/vector-all-season-4-vectorallseason4.html``.
``https://www.halfords.com/190230.html`` and
``https://www.halfords.com/vectorallseason4.html`` lead to the same pages.
Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class HalfordsRetailer(StructuredDataRetailer):
    """Halfords in the United Kingdom."""

    name = "halfords"
    display_name = "Halfords"
    item_identifier_description = (
        "The number before '.html' at the end of the product address, for example 190230. For tyres, the "
        "last word before '.html', for example vectorallseason4."
    )
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.halfords.com", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    # Either a number of six or more digits, or a tyre's name: letters followed
    # by a digit, only under /tyres/<brand>/ or in the short address. Halfords'
    # advice pages also end in ".html", so other words are not accepted.
    item_identifier_pattern = re.compile(
        r"(?:[/-](?=\d{6,}\.html)|^/(?:tyres/[^/?#]+/[^/?#]*-)?(?=[a-z]+\d))([a-z0-9]+)\.html(?:[?#]|$)"
    )
    item_path_template = "/{item_identifier}.html"
