"""Praxis retailer.

Items are identified by the number at the end of the product address,
for example ``10066476`` in
``https://www.praxis.nl/tegels-vloeren/laminaat/laminaat-planken/decomode-laminaat-...-2-535m2/10066476``.
Praxis redirects ``/<any word>/<number>`` to the full address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class PraxisRetailer(StructuredDataRetailer):
    """Praxis in the Netherlands."""

    name = "praxis"
    display_name = "Praxis"
    item_identifier_description = "The number at the end of the product address, for example 10066476."
    locales = {
        LocaleCode.NETHERLANDS: RetailerLocale(
            LocaleCode.NETHERLANDS, "www.praxis.nl", Currency.EURO, "nl-NL,nl;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"/(\d{7,})/?(?:[?#]|$)")
    item_path_template = "/item/{item_identifier}"
