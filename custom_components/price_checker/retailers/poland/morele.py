"""Morele retailer.

Items are identified by the number at the end of the product address,
for example ``600891627`` in
``https://www.morele.net/kawa-ziarnista-lavazza-qualita-oro-1-kg-italiano-classico-1-kg-kubki-600891627/``.
Morele redirects ``/<any word>-<number>/`` to the full address. Brand pages
have shorter numbers and are not recognised.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class MoreleRetailer(StructuredDataRetailer):
    """Morele in Poland."""

    name = "morele"
    display_name = "Morele"
    item_identifier_description = "The number at the end of the product address, for example 600891627."
    locales = {
        LocaleCode.POLAND: RetailerLocale(
            LocaleCode.POLAND, "www.morele.net", Currency.POLISH_ZLOTY, "pl-PL,pl;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"^/[^/?#]*-(\d{7,})/?(?:[?#]|$)")
    item_path_template = "/item-{item_identifier}/"
