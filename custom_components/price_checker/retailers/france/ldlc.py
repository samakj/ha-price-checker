"""LDLC retailer.

Items are identified by the code after ``/fiche/``, for example
``PB00770905`` in ``https://www.ldlc.com/fiche/PB00770905.html``.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class LdlcRetailer(StructuredDataRetailer):
    """LDLC in France."""

    name = "ldlc"
    display_name = "LDLC"
    item_identifier_description = "The code after '/fiche/' in the product address, for example PB00770905."
    locales = {
        LocaleCode.FRANCE: RetailerLocale(LocaleCode.FRANCE, "www.ldlc.com", Currency.EURO, "fr-FR,fr;q=0.9,en;q=0.8")
    }
    item_identifier_pattern = re.compile(r"/fiche/(PB\d+)\.html", re.IGNORECASE)
    item_path_template = "/fiche/{item_identifier}.html"
