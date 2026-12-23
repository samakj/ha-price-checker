"""Power retailer.

Items are identified by the number after ``p-`` at the end of the
product address, for example ``4532349`` in
``https://www.power.no/mobil-og-foto/smartklokker-og-wearables/smartklokke/apple-watch-series-12-.../p-4532349/``.
Power serves the product at ``/<any word>/p-<number>/``.

Prices come from the page's structured product data (see
``StructuredDataRetailer``).
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class PowerRetailer(StructuredDataRetailer):
    """Power in Norway."""

    name = "power"
    display_name = "Power"
    item_identifier_description = "The number after 'p-' at the end of the product address, for example 4532349."
    locales = {
        LocaleCode.NORWAY: RetailerLocale(
            LocaleCode.NORWAY, "www.power.no", Currency.NORWEGIAN_KRONE, "nb-NO,nb;q=0.9,no;q=0.8,en;q=0.7"
        )
    }
    item_identifier_pattern = re.compile(r"/p-(\d+)/?(?:[?#]|$)")
    item_path_template = "/item/p-{item_identifier}/"
