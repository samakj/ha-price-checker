"""Barnes & Noble retailer.

Items are identified by the 13 digit EAN (ISBN) of one edition, for
example ``9798217118748`` in
``https://www.barnesandnoble.com/w/the-bakery-dragon-and-the-giant-cookie-devin-elle-kurtz/1149731561?ean=9798217118748``.
``https://www.barnesandnoble.com/w/?ean=9798217118748`` redirects to the
book. A link without ``?ean=`` is not recognised: choose the edition
(hardcover, paperback, eBook) on the page first.

The page lists every edition with its own price; the edition with this
EAN is used.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class BarnesAndNobleRetailer(StructuredDataRetailer):
    """Barnes & Noble in the United States."""

    name = "barnes_and_noble"
    display_name = "Barnes & Noble"
    item_identifier_description = (
        "The 13 digit EAN (ISBN) of the edition, from '?ean=' in the product address, for example 9798217118748."
    )
    locales = {
        LocaleCode.UNITED_STATES: RetailerLocale(
            LocaleCode.UNITED_STATES, "www.barnesandnoble.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"[?&]ean=(\d{13})(?:[&#]|$)")
    item_path_template = "/w/?ean={item_identifier}"
