"""Costco retailer.

Items are identified by the number after ``/p/`` in the product address, for
example ``486872`` in
``https://www.costco.co.uk/Garden-Sheds-Patio/.../p/486872``.
``https://www.costco.co.uk/p/486872`` redirects to the full address.

Costco's product pages have no schema.org data, only Open Graph price tags,
and those say nothing about stock. The item counts as available while the
page has an "Add to cart" button.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..base import Currency, LocaleCode, ProductInformation, RetailerLocale, StructuredDataRetailer


class CostcoRetailer(StructuredDataRetailer):
    """Costco in the United Kingdom."""

    name = "costco"
    display_name = "Costco"
    item_identifier_description = "The number after '/p/' in the product address, for example 486872."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.costco.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    item_identifier_pattern = re.compile(r"/p/(\d+)(?:[/?#]|$)")
    item_path_template = "/p/{item_identifier}"

    def is_available(self, soup: BeautifulSoup, information: ProductInformation) -> bool:
        """Available while the page offers an "Add to cart" button."""
        add_to_cart_button = soup.select_one("[data-cy^='addtocart-button']")
        return information.price is not None and add_to_cart_button is not None
