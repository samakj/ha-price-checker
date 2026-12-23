"""IKEA retailer.

Items are identified by the article number at the end of the product
address, for example ``50636664`` in
``https://www.ikea.com/gb/en/p/birgittaroenn-duvet-cover-and-2-pillowcases-white-50636664/``.
Combinations of several articles have numbers starting with ``s``, for
example ``s49932385``.

Every IKEA country shares the host ``www.ikea.com`` and is told apart by the
start of the path (``/gb/en/``), so this retailer finds the locale from the
path instead of the host name. ``/gb/en/p/-50636664/`` redirects to the full
product address. Prices come from the page's schema.org product data.
"""

from __future__ import annotations

import re
from urllib.parse import urlparse

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer

_HOST_NAME = "www.ikea.com"


class IkeaRetailer(StructuredDataRetailer):
    """IKEA, one locale per country site."""

    name = "ikea"
    display_name = "IKEA"
    item_identifier_description = "The number at the end of the product address, for example 50636664."
    locales = {
        locale.code: locale
        for locale in (
            RetailerLocale(LocaleCode.UNITED_KINGDOM, _HOST_NAME, Currency.BRITISH_POUND, "en-GB,en;q=0.9"),
            RetailerLocale(LocaleCode.GERMANY, _HOST_NAME, Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.FRANCE, _HOST_NAME, Currency.EURO, "fr-FR,fr;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.NETHERLANDS, _HOST_NAME, Currency.EURO, "nl-NL,nl;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.SPAIN, _HOST_NAME, Currency.EURO, "es-ES,es;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.ITALY, _HOST_NAME, Currency.EURO, "it-IT,it;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.SWEDEN, _HOST_NAME, Currency.SWEDISH_KRONA, "sv-SE,sv;q=0.9,en;q=0.8"),
            RetailerLocale(LocaleCode.UNITED_STATES, _HOST_NAME, Currency.UNITED_STATES_DOLLAR, "en-US,en;q=0.9"),
        )
    }
    item_identifier_pattern = re.compile(r"/p/(?:[^/?#]*-)?(s?\d{8})/?(?:[?#]|$)", re.IGNORECASE)

    #: Start of the path of each locale's site, for example ``gb/en``.
    _site_path = {
        LocaleCode.UNITED_KINGDOM: "gb/en",
        LocaleCode.GERMANY: "de/de",
        LocaleCode.FRANCE: "fr/fr",
        LocaleCode.NETHERLANDS: "nl/nl",
        LocaleCode.SPAIN: "es/es",
        LocaleCode.ITALY: "it/it",
        LocaleCode.SWEDEN: "se/sv",
        LocaleCode.UNITED_STATES: "us/en",
    }

    def build_home_page_url(self, locale_code: LocaleCode) -> str:
        """The country site's home page, for example ``https://www.ikea.com/gb/en/``."""
        return f"https://{_HOST_NAME}/{self._site_path[locale_code]}/"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """``https://www.ikea.com/<country>/<language>/p/-<number>/``."""
        return f"https://{_HOST_NAME}/{self._site_path[locale_code]}/p/-{item_identifier}/"

    def parse_url(self, url: str) -> tuple[LocaleCode, str] | None:
        """Find the locale from the start of the path, not the host name."""
        parsed_url = urlparse(url.strip())
        if (parsed_url.hostname or "").removeprefix("www.") != _HOST_NAME.removeprefix("www."):
            return None
        for locale_code, site_path in self._site_path.items():
            if parsed_url.path.lower().startswith(f"/{site_path}/"):
                item_identifier = self.extract_item_identifier(parsed_url.path)
                return (locale_code, item_identifier.lower()) if item_identifier else None
        return None
