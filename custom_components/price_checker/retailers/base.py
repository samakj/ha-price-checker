"""Abstract base class that every retailer must extend.

A retailer knows three things:

1. Which locales it supports and which web address each locale lives on
   (for example Amazon's ``de`` locale lives on ``www.amazon.de``).
2. How to turn an item identifier into a product page address, and how to
   pull the item identifier back out of a product page address.
3. How to read the price, currency, availability and product name out of the
   HTML of a product page.

This module deliberately does not import anything from Home Assistant so that
retailers can be unit tested on their own.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
import html as html_entities
import json
import re
from typing import Any, ClassVar
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

#: Bot check pages from protection services used by many shops. Checked for
#: every retailer, in addition to the retailer's own ``blocked_page_markers``.
COMMON_BLOCKED_PAGE_MARKERS: tuple[str, ...] = (
    # Akamai Bot Manager's behavioural challenge page.
    "sec-if-cpt-container",
    # Akamai's "Access Denied" page.
    "errors.edgesuite.net",
    # AWS WAF's JavaScript challenge page, served with status 202 (Amazon).
    "awsWafIntegration",
)


class ProductPageParseError(Exception):
    """Raised when a product page does not contain the information we need."""


class LocaleCode(StrEnum):
    """Short codes for the regional storefronts, as the user sees them.

    The values are stored in config entries, so never change one once
    released.
    """

    AUSTRALIA = "au"
    AUSTRIA = "at"
    CANADA = "ca"
    FRANCE = "fr"
    GERMANY = "de"
    #: One storefront for every country.
    GLOBAL = "global"
    IRELAND = "ie"
    ITALY = "it"
    NETHERLANDS = "nl"
    NORWAY = "no"
    POLAND = "pl"
    SPAIN = "es"
    SWEDEN = "se"
    SWITZERLAND = "ch"
    UNITED_KINGDOM = "uk"
    UNITED_STATES = "us"

    @property
    def country_code(self) -> str | None:
        """ISO 3166 country code, or ``None`` when not tied to one country."""
        if self is LocaleCode.GLOBAL:
            return None
        return "GB" if self is LocaleCode.UNITED_KINGDOM else self.value.upper()


class Currency(StrEnum):
    """ISO 4217 codes of the currencies the storefronts sell in."""

    AUSTRALIAN_DOLLAR = "AUD"
    BRITISH_POUND = "GBP"
    CANADIAN_DOLLAR = "CAD"
    EURO = "EUR"
    NORWEGIAN_KRONE = "NOK"
    POLISH_ZLOTY = "PLN"
    SWEDISH_KRONA = "SEK"
    SWISS_FRANC = "CHF"
    UNITED_STATES_DOLLAR = "USD"


class ItemCondition(StrEnum):
    """Whether an item is new or has been used before."""

    NEW = "new"
    OPEN_BOX = "open_box"
    REFURBISHED = "refurbished"
    USED = "used"
    DAMAGED = "damaged"


@dataclass(frozen=True)
class RetailerLocale:
    """Describes one regional storefront of a retailer.

    Attributes:
        code: Short code the user sees and selects, for example ``de``.
        host_name: Host name of the storefront, for example ``www.amazon.de``.
        currency: ISO 4217 currency code used when the page does not state one.
        accept_language: Value for the ``Accept-Language`` request header so
            requests look like they come from a browser in that country.
    """

    code: LocaleCode
    host_name: str
    currency: Currency
    accept_language: str


@dataclass
class ProductInformation:
    """The result of parsing a single product page.

    ``price`` is ``None`` when the page loaded correctly but showed no price,
    which usually means the item is out of stock.

    ``currency`` is text rather than a ``Currency`` because it is whatever the
    page states, which can be any currency (Etsy sellers choose their own).

    ``image_url`` is the address of the product's picture on the shop's own
    server. ``seller``, ``condition`` and ``delivery_cost`` describe the offer
    the price belongs to. Each is ``None`` when the shop does not state it;
    in particular, a ``delivery_cost`` of ``None`` means unknown and ``0.0``
    means free. It is in the same currency as the price.
    """

    price: float | None
    currency: str | None
    available: bool
    product_name: str | None = None
    image_url: str | None = None
    seller: str | None = None
    condition: ItemCondition | None = None
    delivery_cost: float | None = None


class Retailer(ABC):
    """Base class for all retailers.

    To add a retailer, create a new module in the ``retailers`` folder that
    defines a subclass of this class. It is discovered automatically; see
    ``docs/adding_a_retailer.md``.

    Subclasses must set the class attributes ``name``, ``display_name``,
    ``locales`` and ``item_identifier_description`` and implement
    ``build_item_url``, ``extract_item_identifier`` and
    ``parse_product_page``.
    """

    #: Unique, lower case, stable key. Stored in config entries, so never
    #: change it once released.
    name: ClassVar[str]

    #: Human readable name shown in the user interface.
    display_name: ClassVar[str]

    #: Supported storefronts keyed by locale code.
    locales: ClassVar[dict[LocaleCode, RetailerLocale]]

    #: Explains to users what the item identifier is and where to find it.
    item_identifier_description: ClassVar[str]

    #: Text fragments that only appear on "are you a robot" pages. If one is
    #: found in a response the scraper treats the request as blocked. Markers
    #: for protection services many shops share are in
    #: ``COMMON_BLOCKED_PAGE_MARKERS`` and need not be repeated here.
    blocked_page_markers: ClassVar[tuple[str, ...]] = ()

    #: ``True`` for retailers read through the shop's API, which need keys
    #: from the shop (see ``api_base.py``).
    requires_api_keys: ClassVar[bool] = False

    # ------------------------------------------------------------------
    # Methods each retailer must implement
    # ------------------------------------------------------------------

    @abstractmethod
    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Return the product page address for an item in a locale."""

    @abstractmethod
    def extract_item_identifier(self, path: str) -> str | None:
        """Return the item identifier found in the path of a product address.

        ``path`` is everything after the host name, for example
        ``/Some-Product/dp/B0ABCDEFGH?ref=xyz``. Return ``None`` when the path
        is not a product page.
        """

    @abstractmethod
    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read price, availability and name from the HTML of a product page.

        ``item_identifier`` is the item that was asked for, when known. Pages
        that list several variants (sizes, formats) need it to pick the right
        one; other retailers can ignore it.

        Raise ``ProductPageParseError`` when the page is not recognisable as a
        product page, so the error is reported instead of a wrong price.
        """

    # ------------------------------------------------------------------
    # Shared behaviour that retailers can use or override
    # ------------------------------------------------------------------

    def get_locale(self, locale_code: LocaleCode) -> RetailerLocale:
        """Return the locale with the given code or raise ``KeyError``."""
        return self.locales[locale_code]

    def build_home_page_url(self, locale_code: LocaleCode) -> str:
        """Return the home page address, used to warm up a new session."""
        return f"https://{self.get_locale(locale_code).host_name}/"

    def find_locale_for_host_name(self, host_name: str) -> LocaleCode | None:
        """Return the locale code whose host name matches, ignoring ``www.``."""
        normalised_host_name = _strip_www(host_name.lower())
        for locale in self.locales.values():
            if _strip_www(locale.host_name) == normalised_host_name:
                return locale.code
        return None

    def parse_url(self, url: str) -> tuple[LocaleCode, str] | None:
        """Return ``(locale_code, item_identifier)`` for a product address.

        Returns ``None`` when the address does not belong to this retailer or
        is not a product page.
        """
        parsed_url = urlparse(url.strip())
        if not parsed_url.hostname:
            return None
        locale_code = self.find_locale_for_host_name(parsed_url.hostname)
        if locale_code is None:
            return None
        path = parsed_url.path
        if parsed_url.query:
            path = f"{path}?{parsed_url.query}"
        item_identifier = self.extract_item_identifier(path)
        if not item_identifier:
            return None
        return locale_code, item_identifier

    def resolve_image_url(self, image_url: str | None, locale_code: LocaleCode) -> str | None:
        """Return the full ``https`` address of an image named in a page.

        Pages may leave out the host name or the ``https:``. Plain ``http``
        addresses are changed to ``https``, because browsers do not load them
        on a Home Assistant page that is itself served over ``https``.
        """
        if not image_url or not image_url.strip():
            return None
        full_url = urljoin(f"https://{self.get_locale(locale_code).host_name}/", image_url.strip())
        if full_url.startswith("http://"):
            full_url = f"https://{full_url.removeprefix('http://')}"
        # Anything else is not an address, such as an image held in the page.
        return full_url if full_url.startswith("https://") else None

    def is_blocked_page(self, html: str) -> bool:
        """Return ``True`` when the HTML looks like a bot check page."""
        lower_case_html = html.lower()
        return any(
            marker.lower() in lower_case_html for marker in (*COMMON_BLOCKED_PAGE_MARKERS, *self.blocked_page_markers)
        )


class StructuredDataRetailer(Retailer):
    """Base class for shops whose product pages describe themselves.

    Most shops embed the price, currency and stock of a product in the page
    for search engines: schema.org JSON linked data, schema.org microdata or
    Open Graph product tags. For those shops a retailer only needs to say
    where its product pages are; ``parse_product_page`` reads whichever of
    the three the page has (see ``read_structured_product_information``).

    Subclasses set ``name``, ``display_name``, ``locales``,
    ``item_identifier_description`` and:

    - ``item_identifier_pattern``: a regular expression whose first group is
      the item identifier in a product address path.
    - ``item_path_template``: the path of a product page, with
      ``{item_identifier}`` where the identifier goes. Shops usually redirect
      a short path like this to the full product address.

    Override ``is_available`` when the page's data does not show stock.
    """

    item_identifier_pattern: ClassVar[re.Pattern[str]]
    item_path_template: ClassVar[str]

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        """Fill ``item_path_template`` in on the locale's host."""
        host_name = self.get_locale(locale_code).host_name
        return f"https://{host_name}{self.item_path_template.format(item_identifier=item_identifier)}"

    def extract_item_identifier(self, path: str) -> str | None:
        """Return the first group of ``item_identifier_pattern``."""
        match = self.item_identifier_pattern.search(path)
        return match.group(1) if match else None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        """Read the page's structured product data."""
        soup = BeautifulSoup(html, "html.parser")
        information = read_structured_product_information(soup, item_identifier, locale_code.country_code)
        if information is None:
            raise ProductPageParseError(f"Page does not look like a {self.display_name} product page")
        information.currency = information.currency or self.get_locale(locale_code).currency
        information.image_url = self.resolve_image_url(information.image_url, locale_code)
        # Without a price there is nothing to buy, whatever the data says.
        information.available = information.price is not None and self.is_available(soup, information)
        return information

    def is_available(self, soup: BeautifulSoup, information: ProductInformation) -> bool:
        """Return whether the item can be bought. By default, what the data says."""
        return information.available


# ----------------------------------------------------------------------
# Helper functions shared by retailers
# ----------------------------------------------------------------------

_PRICE_NUMBER_PATTERN = re.compile(r"\d[\d.,\s\u00a0\u202f']*")


def parse_price_text(text: str | None) -> float | None:
    """Turn price text such as ``£1,234.56`` or ``1.234,56 €`` into a number.

    The last ``.`` or ``,`` is treated as the decimal separator when it is
    followed by one or two digits; every other separator is treated as a
    thousands separator. Returns ``None`` when no number is found.
    """
    if not text:
        return None
    match = _PRICE_NUMBER_PATTERN.search(text)
    if match is None:
        return None
    number_text = re.sub(r"[\s\u00a0\u202f']", "", match.group(0)).rstrip(".,")
    last_separator_position = max(number_text.rfind("."), number_text.rfind(","))
    if last_separator_position == -1:
        return float(number_text)
    digits_after_separator = len(number_text) - last_separator_position - 1
    whole_part = re.sub(r"[.,]", "", number_text[:last_separator_position])
    fraction_part = number_text[last_separator_position + 1 :]
    if digits_after_separator in (1, 2):
        return float(f"{whole_part or '0'}.{fraction_part}")
    # Three digits after the separator means it was a thousands separator.
    return float(f"{whole_part}{fraction_part}")


def find_json_linked_data_products(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Return every schema.org ``Product`` object embedded in the page.

    Many shops describe their products for search engines in
    ``<script type="application/ld+json">`` blocks. Reading those is far more
    stable than relying on the visual layout of the page.
    """
    products: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            document = json.loads(script.string or "")
        except (TypeError, ValueError):
            continue
        for node in _walk_json_linked_data(document):
            node_type = node.get("@type")
            node_types = node_type if isinstance(node_type, list) else [node_type]
            if "Product" in node_types or "ProductGroup" in node_types:
                products.append(node)
    return products


def read_json_linked_data_offer(product: dict[str, Any], country_code: str | None = None) -> ProductInformation | None:
    """Read price, currency, availability and offer details from a ``Product``.

    Handles ``offers`` given as a single ``Offer``, a list of offers or an
    ``AggregateOffer``. The item is available when any offer is in stock, or,
    when no offer states its availability, when there is a price. The seller,
    condition and delivery cost come from the offer with the lowest price.
    ``country_code`` is where the item would be delivered. Returns ``None``
    when the product has no usable offer.
    """
    offers = product.get("offers")
    if offers is None and isinstance(product.get("hasVariant"), list):
        # A ProductGroup lists its offers on each variant.
        offers = [variant.get("offers") for variant in product["hasVariant"] if isinstance(variant, dict)]
    offer_list = _flatten_offers(offers)
    if not offer_list:
        return None

    lowest_price: float | None = None
    lowest_price_offer = offer_list[0]
    currency: str | None = None
    available = False
    any_availability_given = False
    for offer in offer_list:
        price_value = offer.get("price", offer.get("lowPrice"))
        if price_value is None:
            price_value = _read_price_specification(offer.get("priceSpecification"))
        price = parse_price_text(str(price_value)) if price_value is not None else None
        if price is not None and (lowest_price is None or price < lowest_price):
            lowest_price = price
            lowest_price_offer = offer
        currency = currency or offer.get("priceCurrency")
        availability = str(offer.get("availability", ""))
        any_availability_given = any_availability_given or bool(availability)
        if availability.rsplit("/", 1)[-1] in ("InStock", "LimitedAvailability", "OnlineOnly", "PreOrder"):
            available = True

    # A shop that gives a price but says nothing about stock is selling it.
    if not any_availability_given:
        available = lowest_price is not None

    name = product.get("name")
    return ProductInformation(
        price=lowest_price,
        currency=currency,
        available=available,
        # Some shops escape characters twice, giving "&amp;" in the data.
        product_name=html_entities.unescape(str(name)).strip() if name else None,
        image_url=_read_image(product.get("image")),
        seller=_read_seller(lowest_price_offer.get("seller") or lowest_price_offer.get("offeredBy")),
        condition=parse_condition(lowest_price_offer.get("itemCondition") or product.get("itemCondition")),
        delivery_cost=_read_delivery_cost(lowest_price_offer.get("shippingDetails"), currency, country_code),
    )


#: schema.org ``OfferItemCondition`` values and Open Graph's shorter words.
_CONDITIONS = {
    "newcondition": ItemCondition.NEW,
    "new": ItemCondition.NEW,
    "refurbishedcondition": ItemCondition.REFURBISHED,
    "refurbished": ItemCondition.REFURBISHED,
    "usedcondition": ItemCondition.USED,
    "used": ItemCondition.USED,
    "pre-owned": ItemCondition.USED,
    "damagedcondition": ItemCondition.DAMAGED,
}


def parse_condition(value: Any) -> ItemCondition | None:
    """Turn text such as ``https://schema.org/NewCondition`` into a condition."""
    if isinstance(value, list):
        value = value[0] if value else None
    if not isinstance(value, str):
        return None
    return _CONDITIONS.get(value.rsplit("/", 1)[-1].strip().lower())


def _read_image(image: Any) -> str | None:
    """Return the first address from an ``image``: text, an object or a list."""
    if isinstance(image, list):
        return next((address for address in map(_read_image, image) if address), None)
    if isinstance(image, dict):
        return _read_image(image.get("contentUrl") or image.get("url"))
    return html_entities.unescape(image).strip() or None if isinstance(image, str) else None


def _read_seller(seller: Any) -> str | None:
    """Return the name from a ``seller``: text, an object or a list."""
    if isinstance(seller, list):
        return next((name for name in map(_read_seller, seller) if name), None)
    if isinstance(seller, dict):
        return _read_seller(seller.get("name"))
    return html_entities.unescape(seller).strip() or None if isinstance(seller, str) else None


def _read_delivery_cost(shipping_details: Any, currency: str | None, country_code: str | None) -> float | None:
    """Return the lowest delivery cost to a country from ``shippingDetails``.

    Costs for other countries or in another currency are left out. Several
    costs for one country are usually different delivery speeds.
    """
    costs: list[float] = []
    for details in shipping_details if isinstance(shipping_details, list) else [shipping_details]:
        if not isinstance(details, dict) or not _delivers_to(details.get("shippingDestination"), country_code):
            continue
        rates = details.get("shippingRate")
        for rate in rates if isinstance(rates, list) else [rates]:
            if not isinstance(rate, dict) or rate.get("value") is None:
                continue
            if currency and rate.get("currency") and rate["currency"] != currency:
                continue
            cost = parse_price_text(str(rate["value"]))
            if cost is not None:
                costs.append(cost)
    return min(costs) if costs else None


def _delivers_to(destinations: Any, country_code: str | None) -> bool:
    """Return whether a ``shippingDestination`` covers a country.

    A destination that names no country is taken to cover every country.
    """
    countries: list[str] = []
    for destination in destinations if isinstance(destinations, list) else [destinations]:
        if not isinstance(destination, dict):
            continue
        address_countries = destination.get("addressCountry")
        for country in address_countries if isinstance(address_countries, list) else [address_countries]:
            name = country.get("name") if isinstance(country, dict) else country
            if name:
                countries.append(str(name).upper())
    return not countries or country_code is None or country_code in countries


def read_structured_product_information(
    soup: BeautifulSoup, item_identifier: str | None = None, country_code: str | None = None
) -> ProductInformation | None:
    """Read the product from whichever structured data the page has.

    ``item_identifier`` picks the right variant when the JSON linked data
    lists several (see ``_select_variant``). ``country_code`` picks the right
    delivery cost when several countries are listed.

    Tried in this order, and the first with a price wins:

    1. schema.org JSON linked data (``<script type="application/ld+json">``).
    2. schema.org microdata (``itemprop="price"`` and friends).
    3. Open Graph product tags (``<meta property="product:price:amount">``).

    When none has a price but JSON linked data describes a product, that
    product is returned with no price (usually out of stock). Returns
    ``None`` when the page has no product data at all. The image falls back
    to the page's Open Graph image, and may lack a host name (see
    ``Retailer.resolve_image_url``).
    """
    information = _read_first_structured_product(soup, item_identifier, country_code)
    if information is not None and information.image_url is None:
        information.image_url = read_open_graph_image(soup)
    return information


def _read_first_structured_product(
    soup: BeautifulSoup, item_identifier: str | None, country_code: str | None
) -> ProductInformation | None:
    """Try each kind of structured data in turn."""
    product_without_price: ProductInformation | None = None
    page_address = _read_page_address(soup)
    for product in find_json_linked_data_products(soup):
        variant = _select_variant(product, item_identifier, page_address)
        information = read_json_linked_data_offer(variant, country_code)
        if information is None:
            continue
        # A variant may leave out what is the same for the whole group.
        information.image_url = information.image_url or _read_image(product.get("image"))
        information.condition = information.condition or parse_condition(product.get("itemCondition"))
        if information.price is not None:
            return information
        product_without_price = product_without_price or information

    for reader in (_read_microdata, _read_open_graph):
        information = reader(soup)
        if information is not None and information.price is not None:
            if information.product_name is None:
                information.product_name = _read_page_title(soup)
            return information
    return product_without_price


def read_open_graph_image(soup: BeautifulSoup) -> str | None:
    """Return the page's ``og:image``, the picture shown when it is shared."""
    element = soup.select_one("meta[property='og:image'][content]")
    return str(element["content"]).strip() or None if element else None


def _read_page_address(soup: BeautifulSoup) -> str | None:
    """Return the page's own address, from its canonical link or ``og:url``."""
    element = soup.select_one("link[rel='canonical'][href]") or soup.select_one("meta[property='og:url'][content]")
    if element is None:
        return None
    return str(element.get("href") or element.get("content")).split("?", 1)[0].split("#", 1)[0].rstrip("/")


#: Variant fields that can hold the item identifier.
_VARIANT_IDENTIFIER_FIELDS = ("sku", "productID", "gtin", "gtin8", "gtin12", "gtin13", "gtin14", "mpn", "@id", "url")


def _select_variant(product: dict[str, Any], item_identifier: str | None, page_address: str | None) -> dict[str, Any]:
    """Pick the variant of a ``ProductGroup`` that was asked for.

    A product group lists every variant (for example every size or every
    format of a book), each with its own price. The variant is found by:

    1. the item identifier, as a whole word in the variant's ``sku``,
       barcode, ``@id`` or address (``?ean=9798217118748``, ``#sku_8200735``);
    2. otherwise, a variant address equal to the page's own address.

    When neither matches, the whole group is used and the lowest price wins.
    """
    variants = [variant for variant in product.get("hasVariant") or [] if isinstance(variant, dict)]
    if not variants:
        return product
    if item_identifier:
        identifier_pattern = re.compile(rf"(?<![0-9A-Za-z]){re.escape(item_identifier)}(?![0-9A-Za-z])", re.IGNORECASE)
        for variant in variants:
            if any(
                identifier_pattern.search(str(variant[field]))
                for field in _VARIANT_IDENTIFIER_FIELDS
                if variant.get(field)
            ):
                return variant
    if page_address:
        for variant in variants:
            variant_address = str(variant.get("url", "")).split("?", 1)[0].split("#", 1)[0].rstrip("/")
            if variant_address == page_address:
                return variant
    return product


_OUT_OF_STOCK_AVAILABILITY_WORDS = ("outofstock", "out of stock", "oos", "soldout", "discontinued")


def _availability_from_text(text: str | None, has_price: bool) -> bool:
    """Read a schema.org or Open Graph availability value."""
    if not text:
        return has_price
    normalised_text = text.rsplit("/", 1)[-1].strip().lower()
    return has_price and not any(word == normalised_text for word in _OUT_OF_STOCK_AVAILABILITY_WORDS)


def _read_microdata(soup: BeautifulSoup) -> ProductInformation | None:
    """Read ``itemprop="price"``, ``priceCurrency``, ``availability`` and ``name``."""
    price_element = soup.select_one("[itemprop='price']")
    if price_element is None:
        return None
    content = price_element.get("content")
    price_text = content if isinstance(content, str) and content else price_element.get_text(" ", strip=True)
    price = parse_price_text(price_text)
    currency_element = soup.select_one("[itemprop='priceCurrency']")
    availability_element = soup.select_one("[itemprop='availability']")
    return ProductInformation(
        price=price,
        currency=_attribute_or_text(currency_element, "content"),
        available=_availability_from_text(
            _attribute_or_text(availability_element, "href", "content"), price is not None
        ),
        product_name=_read_microdata_product_name(soup),
        condition=parse_condition(_attribute_or_text(soup.select_one("[itemprop='itemCondition']"), "href", "content")),
    )


def _read_microdata_product_name(soup: BeautifulSoup) -> str | None:
    """Return the ``name`` that belongs to the product itself.

    A product scope often contains other scopes, such as a breadcrumb trail
    whose first ``name`` is "Home", so only names whose nearest scope is the
    product count.
    """
    for product_scope in soup.select("[itemscope][itemtype*='schema.org/Product']"):
        for name_element in product_scope.select("[itemprop='name']"):
            if name_element.find_parent(attrs={"itemscope": True}) is product_scope:
                return _attribute_or_text(name_element, "content")
    open_graph_title = soup.select_one("meta[property='og:title'][content]")
    return str(open_graph_title["content"]).strip() if open_graph_title else None


def _read_open_graph(soup: BeautifulSoup) -> ProductInformation | None:
    """Read ``product:price:amount`` (or ``og:price:amount``) and related tags."""

    def meta_content(*properties: str) -> str | None:
        for property_name in properties:
            element = soup.select_one(f"meta[property='{property_name}']")
            if element is not None and element.get("content"):
                return str(element["content"]).strip()
        return None

    price_text = meta_content("product:price:amount", "og:price:amount")
    if price_text is None:
        return None
    price = parse_price_text(price_text)
    return ProductInformation(
        price=price,
        currency=meta_content("product:price:currency", "og:price:currency"),
        available=_availability_from_text(meta_content("product:availability", "og:availability"), price is not None),
        product_name=meta_content("og:title"),
        condition=parse_condition(meta_content("product:condition", "og:condition")),
    )


def _attribute_or_text(element: Any, *attributes: str) -> str | None:
    """Return the first attribute that is set on the element, or else its text."""
    if element is None:
        return None
    for attribute in attributes:
        if element.get(attribute):
            return str(element[attribute]).strip()
    return element.get_text(" ", strip=True) or None


def _read_page_title(soup: BeautifulSoup) -> str | None:
    """Return the text of the first ``<h1>``, used when the data has no name."""
    heading = soup.select_one("h1")
    return heading.get_text(" ", strip=True) if heading else None


#: ``priceType`` values of a price that is not the one being charged.
_NOT_CURRENT_PRICE_TYPES = ("StrikethroughPrice", "ListPrice", "MSRP", "SRP", "InvoicePrice", "MinimumAdvertisedPrice")


def _read_price_specification(price_specification: Any) -> Any:
    """Return the current price from a ``priceSpecification``.

    It may be one specification or a list of them, where the list can also
    hold the crossed out "was" price (``priceType`` ``StrikethroughPrice``).
    """
    specifications = price_specification if isinstance(price_specification, list) else [price_specification]
    for specification in specifications:
        if not isinstance(specification, dict) or specification.get("price") is None:
            continue
        price_type = str(specification.get("priceType", "")).rsplit("/", 1)[-1]
        if price_type not in _NOT_CURRENT_PRICE_TYPES:
            return specification["price"]
    return None


def _flatten_offers(offers: Any) -> list[dict[str, Any]]:
    """Turn the many shapes of ``offers`` into a flat list of offer objects."""
    if offers is None:
        return []
    if isinstance(offers, dict):
        if isinstance(offers.get("offers"), list | dict) and offers.get("@type") == "AggregateOffer":
            nested_offers = _flatten_offers(offers["offers"])
            if nested_offers:
                return nested_offers
        return [offers]
    if isinstance(offers, list):
        flattened: list[dict[str, Any]] = []
        for offer in offers:
            flattened.extend(_flatten_offers(offer))
        return flattened
    return []


def _walk_json_linked_data(document: Any) -> Iterator[dict[str, Any]]:
    """Yield every object in a JSON linked data document, including ``@graph``."""
    if isinstance(document, list):
        for item in document:
            yield from _walk_json_linked_data(item)
    elif isinstance(document, dict):
        yield document
        if "@graph" in document:
            yield from _walk_json_linked_data(document["@graph"])


def _strip_www(host_name: str) -> str:
    """Remove a leading ``www.`` from a host name."""
    return host_name[4:] if host_name.startswith("www.") else host_name
