"""GameStop retailer.

Items are identified by the number at the end of the product address,
for example ``454308`` in
``https://www.gamestop.com/toys-games/trading-cards/products/pokemon-...-bundle/454308.html``.
GameStop redirects ``/products/<any word>/<number>.html`` to the full
address.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class GameStopRetailer(StructuredDataRetailer):
    """GameStop in the United States."""

    name = "gamestop"
    display_name = "GameStop"
    item_identifier_description = "The number before '.html' at the end of the product address, for example 454308."
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.gamestop.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/products/(?:[^?#]+/)?(\d+)\.html")
    item_path_template = "/products/item/{item_identifier}.html"
