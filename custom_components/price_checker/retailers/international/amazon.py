"""Amazon retailer.

Items are identified by their ASIN (Amazon Standard Identification Number), a
10 character code found in every product address after ``/dp/``, for example
``https://www.amazon.de/Some-Product/dp/B0ABCDEFGH``.

The price is read from the "buy box" on the right of the product page.
Availability is decided by whether the page has an "Add to basket" or
"Buy now" button, which works the same in every language.
"""

from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..base import (
    Currency,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
    RetailerLocale,
    parse_price_text,
)

_ITEM_IDENTIFIER_PATTERN = re.compile(
    r"/(?:dp|gp/product|gp/aw/d|product|exec/obidos/asin)/([A-Z0-9]{10})(?:[/?]|$)",
    re.IGNORECASE,
)

# Checked in order; the first one that contains a price wins. Strike-through
# "was" prices use the ``a-text-price`` class and are excluded.
_PRICE_SELECTORS = (
    "#corePrice_feature_div .a-price:not(.a-text-price) .a-offscreen",
    "#corePriceDisplay_desktop_feature_div .a-price:not(.a-text-price) .a-offscreen",
    "#apex_desktop .a-price:not(.a-text-price) .a-offscreen",
    "#apex_offerDisplay_desktop .a-price:not(.a-text-price) .a-offscreen",
    "#price_inside_buybox",
    "#newBuyBoxPrice",
    "#priceblock_dealprice",
    "#priceblock_ourprice",
    "#kindle-price",
    "#price",
)

# Hidden inputs that hold the plain numeric price on many product pages.
_HIDDEN_PRICE_SELECTORS = (
    "input#twister-plus-price-data-price",
    "input#attach-base-product-price",
)

# The main picture of most products, then of books.
_IMAGE_SELECTORS = ("#landingImage", "#imgBlkFront", "#ebooksImgBlkFront")

# The seller's name: a link for other sellers, plain text for Amazon itself.
_SELLER_SELECTORS = (
    "#sellerProfileTriggerId",
    "#merchantInfoFeature_feature_div .offer-display-feature-text-message",
)

# How each storefront writes that delivery is free, in lower case.
_FREE_DELIVERY_WORDS = ("free", "kostenlos", "gratis", "gratuit", "gratuita", "darmowa", "fri")


class AmazonRetailer(Retailer):
    """Amazon storefronts in Europe and North America."""

    name = "amazon"
    display_name = "Amazon"
    item_identifier_description = (
        "The 10 character ASIN found after /dp/ in the product address, for example B0ABCDEFGH."
    )
    locales = {
        locale.code: locale
        for locale in (
            RetailerLocale(LocaleCode.UNITED_KINGDOM, "www.amazon.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"),
            RetailerLocale(LocaleCode.IRELAND, "www.amazon.ie", Currency.EURO, "en-IE,en;q=0.9"),
            RetailerLocale(LocaleCode.GERMANY, "www.amazon.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.FRANCE, "www.amazon.fr", Currency.EURO, "fr-FR,fr;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.ITALY, "www.amazon.it", Currency.EURO, "it-IT,it;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.SPAIN, "www.amazon.es", Currency.EURO, "es-ES,es;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.NETHERLANDS, "www.amazon.nl", Currency.EURO, "nl-NL,nl;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.SWEDEN, "www.amazon.se", Currency.SWEDISH_KRONA, "sv-SE,sv;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.POLAND, "www.amazon.pl", Currency.POLISH_ZLOTY, "pl-PL,pl;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.UNITED_STATES, "www.amazon.com", Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"),
            RetailerLocale(LocaleCode.CANADA, "www.amazon.ca", Currency.CANADIAN_DOLLAR, "en-CA,en;q=0.9"),
        )
    }
    blocked_page_markers = (
        "/errors/validateCaptcha",
        "api-services-support@amazon.com",
        "Type the characters you see in this image",
    )

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return the short canonical product address ``/dp/<ASIN>``."""
        return f"https://{self.get_locale(locale_code).host_name}/dp/{item_identifier.upper()}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Find the ASIN in a product address path."""
        match = _ITEM_IDENTIFIER_PATTERN.search(path)
        return match.group(1).upper() if match else None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read the buy box price, availability and title."""
        soup = BeautifulSoup(html, "html.parser")

        title_element = soup.select_one("#productTitle")
        product_name = title_element.get_text(strip=True) if title_element else None

        price = self._find_price(soup)

        has_purchase_button = (
            soup.select_one("#add-to-cart-button, #buy-now-button, #add-to-cart-button-ubb") is not None
        )
        available = has_purchase_button and price is not None

        if product_name is None and price is None:
            raise ProductPageParseError("Page does not look like an Amazon product page")

        return ProductInformation(
            price=price,
            currency=self.get_locale(locale_code).currency,
            available=available,
            product_name=product_name,
            image_url=self.resolve_image_url(self._find_image(soup), locale_code),
            seller=self._find_seller(soup),
            delivery_cost=self._find_delivery_cost(soup),
        )

    @staticmethod
    def _find_image(soup: BeautifulSoup) -> str | None:
        """Return the address of the main picture, the large one if given."""
        for selector in _IMAGE_SELECTORS:
            element = soup.select_one(selector)
            if element is not None:
                return str(element.get("data-old-hires") or element.get("src") or "") or None
        return None

    @staticmethod
    def _find_seller(soup: BeautifulSoup) -> str | None:
        """Return the name of the seller in the buy box."""
        for selector in _SELLER_SELECTORS:
            element = soup.select_one(selector)
            if element is not None and (name := element.get_text(" ", strip=True)):
                return name
        return None

    @staticmethod
    def _find_delivery_cost(soup: BeautifulSoup) -> float | None:
        """Return the cost of the first delivery option.

        Free delivery with a condition attached, such as "on your first
        order", may not apply to the user, so its cost counts as unknown.
        """
        element = soup.select_one("[data-csa-c-delivery-price]")
        if element is None:
            return None
        cost_text = str(element["data-csa-c-delivery-price"]).strip()
        if cost_text.lower() in _FREE_DELIVERY_WORDS:
            return None if element.get("data-csa-c-delivery-condition") else 0.0
        return parse_price_text(cost_text)

    @staticmethod
    def _find_price(soup: BeautifulSoup) -> float | None:
        """Return the first price found using the known page layouts."""
        for selector in _PRICE_SELECTORS:
            for element in soup.select(selector):
                price = parse_price_text(element.get_text(strip=True))
                if price:
                    return price
        for selector in _HIDDEN_PRICE_SELECTORS:
            hidden_element = soup.select_one(selector)
            if hidden_element is not None:
                price = parse_price_text(str(hidden_element.get("value", "")))
                if price:
                    return price
        return None
