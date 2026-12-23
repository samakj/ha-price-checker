# Adding a retailer

A retailer is one Python file in the folder for its country under
`custom_components/price_checker/retailers/`: `united_kingdom/`,
`united_states/`, `germany/`, `france/`, `netherlands/`, `spain/`, `italy/`,
`norway/` or `poland/`. A shop with one retailer for several countries goes
in `international/`. For a new country, add a folder with an `__init__.py`
holding a one line docstring. If its locale code or currency is not yet in the
`LocaleCode` or `Currency` enumeration in `retailers/base.py`, add it there. Every file in these folders is imported
automatically, and every class in it that extends `Retailer` is registered. Nothing else needs to change: the new
retailer appears in the "Choose the retailer" list and its addresses are
recognised when pasted.

Before starting, check the shop in the
[retailer survey](retailer_survey.md). Shops marked "Blocked" turn away the
integration's requests, so a page retailer for them will not work. If such a
shop has an official API that anyone can get keys for, write an API retailer
instead (see [Retailers read through an API](#retailers-read-through-an-api)).

## Steps

1. Check the shop serves its pages and has structured data: add it to
   `RETAILERS` in `scripts/survey_retailers.py` and run
   `python scripts/survey_retailers.py --only "<shop name>"`. "Works" with
   JSON-LD, microdata or Open Graph under "Price data" is what you want.
2. Find a short product address the shop redirects to the full one, for
   example `/p/<number>`. Try it once in a browser.
3. Create `retailers/<country>/<shop>.py`. If the page has structured data, extend
   `StructuredDataRetailer` (below): four attributes and two patterns are
   all it takes. Otherwise extend `Retailer` and write the parsing yourself
   (see the full template).
4. Add the shop's addresses to `test_find_retailer_for_url` and an
   identifier to `EXAMPLE_IDENTIFIERS` in `tests/test_retailers.py`, plus a
   test for anything unusual about its pages.
5. Add the retailer to the table in `README.md`.

## Template for shops with structured data

Nearly every shop that works with the integration describes its products
for search engines, so this is the usual case. Most retailers use it;
Amazon, ASOS and Unieuro, whose pages have no structured data, do not.

```python
"""Example Shop retailer.

Items are identified by the number after /p/ in the product address, for
example 12345 in https://www.example-shop.co.uk/kettles/steel-kettle/p/12345.
https://www.example-shop.co.uk/p/12345 redirects to the full address.
"""

from __future__ import annotations

import re

from ..base import Currency, LocaleCode, RetailerLocale, StructuredDataRetailer


class ExampleShopRetailer(StructuredDataRetailer):
    """Example Shop in the United Kingdom."""

    # Stored in config entries: never change it after release.
    name = "example_shop"
    display_name = "Example Shop"
    item_identifier_description = "The number after '/p/' in the product address, for example 12345."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.example-shop.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        )
    }
    # Group 1 is the item identifier, found in the path of a product address.
    item_identifier_pattern = re.compile(r"/p/(\d+)(?:[/?#]|$)")
    # The product page path to request for an item.
    item_path_template = "/p/{item_identifier}"
```

`StructuredDataRetailer.parse_product_page` reads schema.org JSON linked
data, then microdata, then Open Graph tags, uses the locale's currency when
the page gives none, and marks an item without a price as unavailable. When
a page lists several variants (sizes, editions), it picks the one whose
`sku`, barcode, `@id` or address contains the item identifier, or else the
one whose address is the page's own.

Override `is_available(soup, information)` when the data does not show
stock; `united_kingdom/costco.py` checks for the "Add to cart" button. For
a shop with no structured data but its own product data in the page, see
`united_kingdom/asos.py` and `italy/unieuro.py`. Override
`build_item_url`, `build_home_page_url` and `parse_url` when the locale is
in the path rather than the host name; see `ikea.py`.

## Full template

```python
"""Example Shop retailer.

Items are identified by the number at the end of the product address, for
example 12345 in https://www.example-shop.co.uk/product/12345.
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
    find_json_linked_data_products,
    parse_price_text,
    read_json_linked_data_offer,
)

_ITEM_IDENTIFIER_PATTERN = re.compile(r"/product/(\d+)")


class ExampleShopRetailer(Retailer):
    """Example Shop in the United Kingdom and Germany."""

    # Stored in config entries: never change it after release.
    name = "example_shop"
    display_name = "Example Shop"
    item_identifier_description = "The number at the end of the product address, for example 12345."
    locales = {
        LocaleCode.UNITED_KINGDOM: RetailerLocale(
            LocaleCode.UNITED_KINGDOM, "www.example-shop.co.uk", Currency.BRITISH_POUND, "en-GB,en;q=0.9"
        ),
        LocaleCode.GERMANY: RetailerLocale(
            LocaleCode.GERMANY, "www.example-shop.de", Currency.EURO, "de-DE,de;q=0.9,en;q=0.8"
        ),
    }
    # Optional: text that only appears on the shop's "are you a robot" page.
    blocked_page_markers = ("Please verify you are a human",)

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        return f"https://{self.get_locale(locale_code).host_name}/product/{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        match = _ITEM_IDENTIFIER_PATTERN.search(path)
        return match.group(1) if match else None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        soup = BeautifulSoup(html, "html.parser")

        # Structured data is the most stable source when the shop provides it.
        for product in find_json_linked_data_products(soup):
            information = read_json_linked_data_offer(product)
            if information is not None and information.price is not None:
                information.currency = information.currency or self.get_locale(locale_code).currency
                return information

        price_element = soup.select_one(".product-price")
        if price_element is None:
            raise ProductPageParseError("Page does not look like an Example Shop product page")
        return ProductInformation(
            price=parse_price_text(price_element.get_text()),
            currency=self.get_locale(locale_code).currency,
            available=soup.select_one("button.add-to-basket") is not None,
        )
```

## What each part does

| Part                          | Purpose                                                                                                                                                                                                                                                                                                                |
| ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`                        | Unique key saved in each item's config entry. Lower case. Never change it.                                                                                                                                                                                                                                             |
| `display_name`                | Shown in the user interface and the `retailer` attribute.                                                                                                                                                                                                                                                              |
| `locales`                     | Each storefront: code shown to the user, host name, default currency, and the `Accept-Language` a local browser would send.                                                                                                                                                                                            |
| `item_identifier_description` | Shown on the manual entry form to explain what to type.                                                                                                                                                                                                                                                                |
| `blocked_page_markers`        | Text that identifies a bot check page. Such pages often return status 200, so without markers they would be read as a broken product page instead of a block. Markers for services many shops share, such as Akamai and AWS WAF, are already in `COMMON_BLOCKED_PAGE_MARKERS` in `base.py`; add new shared ones there. |
| `build_item_url`              | Item identifier and locale → product page address.                                                                                                                                                                                                                                                                     |
| `extract_item_identifier`     | Path of a product address (everything after the host name, including the query) → item identifier, or `None`.                                                                                                                                                                                                          |
| `parse_product_page`          | HTML → `ProductInformation(price, currency, available, product_name)`, plus `image_url`, `seller`, `condition` and `delivery_cost` when the shop gives them. `item_identifier` is the item asked for when known; use it to pick a variant on pages that list several.                                                  |

`build_item_url` and `extract_item_identifier` must agree: parsing a built
address must give back the same identifier. The manual entry form relies on
this to check and normalise what the user typed, and
`test_built_urls_parse_back` checks it for every retailer automatically.

### Rules for `parse_product_page`

- Return `price=None` when the page is a real product page with no price
  (usually out of stock). The sensor then keeps its last price and shows
  `available: false`.
- Raise `ProductPageParseError` when the page is not a product page at all.
  Never return a guess: a wrong price is worse than an error.
- Leave `seller`, `condition` and `delivery_cost` as `None` when the page does
  not state them. A `delivery_cost` of `0.0` means free, not unknown.
- Pass the picture's address through `resolve_image_url`, which completes
  partial addresses.
- It runs in a worker thread, so it may be slow but must not use `await`.
- Use the `html.parser` parser; it needs no extra packages.

## Retailers read through an API

eBay, Etsy, Best Buy and Kroger are examples (`international/ebay.py` and
the others). Extend `ApiRetailer` from `api_base.py`, or
`ClientCredentialsApiRetailer` when the API hands out tokens for a client ID
and secret (OAuth client credentials). Besides the usual attributes and
address patterns, set:

| Part                        | What it is                                                                                                                              |
| --------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `api_key_fields`            | The values the user enters, as `ApiKeyField(key, secret)`. Add a label for each new `key` to `strings.json` and `translations/en.json`. |
| `api_key_instructions`      | One short paragraph on where to get the keys, shown in the form.                                                                        |
| `api_address`               | Start of every API address. A plain attribute, so tests can point it at a local server.                                                 |
| `async_fetch_product_data`  | Asks the API about one item and returns the response body. Call `raise_for_status` on errors.                                           |
| `async_validate_api_keys`   | One cheap request that fails with `ApiKeysRejectedError` when the keys are wrong. Run before keys are saved.                            |
| `parse_product_page`        | Reads the response body (JSON, see `load_json` and `parse_amount`) instead of HTML.                                                     |
| `token_path`, `token_scope` | Only for `ClientCredentialsApiRetailer`: where tokens come from and the permission asked for.                                           |

Override `raise_for_status` when the API reports errors in its own way, for
example Best Buy answering 403 for both a wrong key and a used up quota.
Raise `ApiKeysRejectedError(message, field="...")` to mark the field at
fault in the form.

Everything else is shared: the config flow asks for the keys the first time
an item from the retailer is added, saves them in their own entry, and the
scraper passes them in at each check. In the command line tool the keys come
from environment variables (see [development.md](development.md#command-line-tool)).

Mark the retailer **🔑 API keys** in the README's tables and add it to the
README's "Retailers that need API keys" table. Test the requests against a
local server, as `tests/test_api_retailers.py` does.

## Optional overrides

| Method                      | Default                               | Override when                                                                                                           |
| --------------------------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `build_home_page_url`       | `https://<host>/`                     | Shoppers normally start somewhere other than the site root. The page is loaded once per new session to collect cookies. |
| `find_locale_for_host_name` | Matches host names ignoring `www.`    | Locales share one host and differ by path.                                                                              |
| `parse_url`                 | Host name → locale, path → identifier | Addresses need special handling, for example short links.                                                               |
| `is_blocked_page`           | Looks for `blocked_page_markers`      | Block detection needs more than a text search.                                                                          |

## Helpers in `base.py`

- `parse_price_text(text)`: `"£1,234.56"`, `"1.234,56 €"`, `"1 299,00 zł"` →
  number. The last `.` or `,` followed by one or two digits is the decimal
  separator.
- `find_json_linked_data_products(soup)`: every schema.org `Product` in the
  page's `application/ld+json` blocks, including those inside `@graph`.
- `read_structured_product_information(soup, item_identifier, country_code)`: what
  `StructuredDataRetailer` uses; JSON linked data, then microdata, then Open
  Graph tags. Use it from your own `parse_product_page` too.
- `read_open_graph_image(soup)`: the page's sharing picture, for shops whose
  product data has none.
- `parse_condition(value)`: a schema.org condition → `ItemCondition`.
- `read_json_linked_data_offer(product, country_code)`: price (lowest offer),
  currency, availability, name, picture and offer details from a schema.org `Product`, handling single offers,
  lists of offers, `AggregateOffer` and product groups with variants.

## Testing a new retailer

Use the command line tool. Set up the development environment first (see
[Setting up](development.md#setting-up-do-this-first)), then:

1. `python scripts/check_price.py list`: the retailer appears, so it was
   discovered.
2. `python scripts/check_price.py check <product address> --save-html`:
   the address is recognised, "Address check" is `ok`, and the page is
   fetched and saved. This shows how the shop responds to the scraper, which
   can differ from what your browser gets.
3. `python scripts/check_price.py parse pages/<file>.html --retailer <name> --locale <code>`:
   repeat while you work on `parse_product_page`, without loading the shop
   again.
4. Check an out of stock item too, and confirm `Available` is `False`.

Then add a test using a saved page, cut down if it is very large:

```python
def test_example_shop_product_page():
    html = (Path(__file__).parent / "pages" / "example_shop_product.html").read_text()
    information = get_retailer("example_shop").parse_product_page(html, LocaleCode.UNITED_KINGDOM)
    assert information.price == 12.99
    assert information.available is True
```

Also add the shop's addresses to `test_find_retailer_for_url`.
