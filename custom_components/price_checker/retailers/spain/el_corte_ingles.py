"""El Corte Inglés retailer.

Items are identified by the department and the product code at the
start of the product address, for example ``electronica/A48667360`` in
``https://www.elcorteingles.es/electronica/A48667360-4548736146624-pr-sony-alpha-a6700-.../``.
``https://www.elcorteingles.es/electronica/A48667360/`` redirects to the full
address; without the department it does not.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ElCorteInglesRetailer(StructuredDataRetailer):
    """El Corte Inglés in Spain."""

    name = "el_corte_ingles"
    display_name = "El Corte Inglés"
    item_identifier_description = (
        "The department and the code starting with 'A' at the start of the product address, "
        "for example electronica/A48667360."
    )
    locales = {
        LocaleCode.SPAIN: RetailerLocale(
            LocaleCode.SPAIN, "www.elcorteingles.es", Currency.EURO, "es-ES,es;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"^/([a-z0-9-]+/A\d{6,})(?:-[^/?#]*)?/?(?:[?#]|$)")
    item_path_template = "/{item_identifier}/"
