"""Castorama retailer.

Items are identified by the end of the product address before
``_CAFR.prd``: the product name and barcode, for example
``seche-serviettes-electrique-a-inertie-fluide-...-sauter-marapi-2/3410532200781``.
Unlike B&Q (the same group), Castorama does not redirect an address
without the product name, so the name is part of the identifier.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class CastoramaRetailer(StructuredDataRetailer):
    """Castorama in France."""

    name = "castorama"
    display_name = "Castorama"
    item_identifier_description = (
        "The end of the product address before '_CAFR.prd', for example "
        "seche-serviettes-electrique-sauter-marapi-2/3410532200781. Pasting the address is easiest."
    )
    locales = {
        LocaleCode.FRANCE: RetailerLocale(
            LocaleCode.FRANCE, "www.castorama.fr", Currency.EURO, "fr-FR,fr;q=0.9,en;q=0.8"
        )
    }
    item_identifier_pattern = re.compile(r"^/([^?#]+/\d{6,})_CAFR\.prd", re.IGNORECASE)
    item_path_template = "/{item_identifier}_CAFR.prd"
