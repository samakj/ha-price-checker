"""Tests for the retailers read through an API: eBay, Best Buy, Kroger and Etsy.

Requests go to a local web server standing in for each API, so no keys or
network are needed.
"""

from __future__ import annotations

import json
from typing import Any

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest

from custom_components.price_checker.retailers import ItemCondition, LocaleCode, ProductPageParseError, get_retailer
from custom_components.price_checker.retailers.api_base import (
    ApiError,
    ApiItemNotFoundError,
    ApiKeysRejectedError,
)
from custom_components.price_checker.retailers.international.ebay import EbayRetailer
from custom_components.price_checker.retailers.international.etsy import EtsyRetailer
from custom_components.price_checker.retailers.united_states.best_buy import BestBuyRetailer
from custom_components.price_checker.retailers.united_states.kroger import KrogerRetailer
from custom_components.price_checker.scraper import (
    ApiKeysRejectedScraperError,
    ItemNotFoundError,
    MissingApiKeysError,
    Scraper,
)

EBAY_KEYS = {"client_id": "client", "client_secret": "secret"}
KROGER_KEYS = {"client_id": "client", "client_secret": "secret", "location_id": "01400330"}
BEST_BUY_KEYS = {"api_key": "key"}
ETSY_KEYS = {"api_key": "keystring", "shared_secret": "shared"}


# ----------------------------------------------------------------------
# Addresses
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "retailer_name", "locale_code", "item_identifier"),
    [
        ("https://www.ebay.co.uk/itm/123456789012", "ebay", "uk", "123456789012"),
        ("https://www.ebay.com/itm/Some-Title/123456789012?hash=x", "ebay", "us", "123456789012"),
        ("https://www.ebay.de/itm/123456789012?var=987654321098", "ebay", "de", "123456789012-987654321098"),
        ("https://www.ebay.co.uk/itm/123456789012?var=0", "ebay", "uk", "123456789012"),
        ("https://www.bestbuy.com/site/apple-airpods-4/6447384.p?skuId=6447384", "best_buy", "us", "6447384"),
        ("https://www.bestbuy.com/product/apple-airpods-4/JJGCQ83JQ5/sku/6447384", "best_buy", "us", "6447384"),
        ("https://www.bestbuy.com/site/6447384.p", "best_buy", "us", "6447384"),
        ("https://www.kroger.com/p/kroger-2-reduced-fat-milk/0001111041700", "kroger", "us", "0001111041700"),
        ("https://www.etsy.com/listing/1234567890/handmade-mug", "etsy", "global", "1234567890"),
        ("https://www.etsy.com/uk/listing/1234567890/handmade-mug?ref=x", "etsy", "global", "1234567890"),
    ],
)
def test_api_retailer_urls(url: str, retailer_name: str, locale_code: LocaleCode, item_identifier: str) -> None:
    """Product addresses are recognised and the item is read from them."""
    assert get_retailer(retailer_name).parse_url(url) == (locale_code, item_identifier)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.ebay.co.uk/sch/i.html?_nkw=kettle",
        "https://www.bestbuy.com/site/searchpage.jsp?st=airpods",
        "https://www.kroger.com/p/milk/12345",
        "https://www.etsy.com/shop/SomeShop",
    ],
)
def test_api_retailer_non_product_urls(url: str) -> None:
    """Search and shop pages are not items."""
    for retailer_name in ("ebay", "best_buy", "kroger", "etsy"):
        assert get_retailer(retailer_name).parse_url(url) is None


def test_ebay_option_is_kept_in_item_url() -> None:
    """An eBay option survives the trip to an address and back."""
    retailer = EbayRetailer()
    url = retailer.build_item_url("123456789012-987654321098", LocaleCode.UNITED_KINGDOM)
    assert url == "https://www.ebay.co.uk/itm/123456789012?var=987654321098"
    assert retailer.parse_url(url) == ("uk", "123456789012-987654321098")


# ----------------------------------------------------------------------
# Reading responses
# ----------------------------------------------------------------------


def _ebay_listing(price: str | None, status: str = "IN_STOCK", title: str = "Kettle &amp; Lid") -> dict[str, Any]:
    listing: dict[str, Any] = {
        "itemId": "v1|123456789012|0",
        "title": title,
        "estimatedAvailabilities": [{"estimatedAvailabilityStatus": status}],
    }
    if price is not None:
        listing["price"] = {"value": price, "currency": "GBP"}
    return listing


def test_ebay_reads_single_listing() -> None:
    information = EbayRetailer().parse_product_page(json.dumps(_ebay_listing("19.99")), LocaleCode.UNITED_KINGDOM)
    assert information.price == 19.99
    assert information.currency == "GBP"
    assert information.available is True
    assert information.product_name == "Kettle & Lid"


def test_ebay_reads_auction_price() -> None:
    listing = _ebay_listing(None)
    listing["currentBidPrice"] = {"value": "5.50", "currency": "GBP"}
    information = EbayRetailer().parse_product_page(json.dumps(listing), LocaleCode.UNITED_KINGDOM)
    assert information.price == 5.5


def test_ebay_reports_cheapest_option_in_stock() -> None:
    """For a listing with options, the cheapest one that can be bought is reported."""
    response = {
        "items": [
            _ebay_listing("9.99", status="OUT_OF_STOCK"),
            _ebay_listing("14.99"),
            _ebay_listing("12.99", status="LIMITED_STOCK"),
        ]
    }
    information = EbayRetailer().parse_product_page(json.dumps(response), LocaleCode.UNITED_KINGDOM)
    assert information.price == 12.99
    assert information.available is True


def test_ebay_all_options_sold_out() -> None:
    response = {"items": [_ebay_listing("9.99", status="OUT_OF_STOCK"), _ebay_listing("8.99", "OUT_OF_STOCK")]}
    information = EbayRetailer().parse_product_page(json.dumps(response), LocaleCode.UNITED_KINGDOM)
    assert information.price == 8.99
    assert information.available is False


@pytest.mark.parametrize("body", ["not json", "[]", '{"errors": []}', '{"items": []}'])
def test_ebay_unreadable_response(body: str) -> None:
    with pytest.raises(ProductPageParseError):
        EbayRetailer().parse_product_page(body, LocaleCode.UNITED_KINGDOM)


def test_best_buy_reads_product() -> None:
    product = {
        "sku": 6447384,
        "name": "AirPods 4",
        "salePrice": 99.99,
        "regularPrice": 129.99,
        "onlineAvailability": True,
    }
    information = BestBuyRetailer().parse_product_page(json.dumps(product), LocaleCode.UNITED_STATES)
    assert (information.price, information.currency, information.available) == (99.99, "USD", True)
    assert information.product_name == "AirPods 4"


def test_best_buy_offer_details() -> None:
    product = {
        "sku": 6447384,
        "salePrice": 99.99,
        "image": "https://pisces.bbystatic.com/a.jpg",
        "condition": "Refurbished",
        "shippingCost": 5.49,
        "freeShipping": False,
    }
    information = BestBuyRetailer().parse_product_page(json.dumps(product), LocaleCode.UNITED_STATES)
    assert information.image_url == "https://pisces.bbystatic.com/a.jpg"
    assert (information.condition, information.delivery_cost) == (ItemCondition.REFURBISHED, 5.49)
    product.update(freeShipping=True, shippingCost="")
    information = BestBuyRetailer().parse_product_page(json.dumps(product), LocaleCode.UNITED_STATES)
    assert information.delivery_cost == 0.0


def test_best_buy_sold_out_and_regular_price() -> None:
    product = {"sku": 6447384, "regularPrice": 129.99, "onlineAvailability": False}
    information = BestBuyRetailer().parse_product_page(json.dumps(product), LocaleCode.UNITED_STATES)
    assert information.price == 129.99
    assert information.available is False


def test_best_buy_unreadable_response() -> None:
    with pytest.raises(ProductPageParseError):
        BestBuyRetailer().parse_product_page('{"error": "x"}', LocaleCode.UNITED_STATES)


def test_ebay_offer_details() -> None:
    listing = _ebay_listing("19.99") | {
        "image": {"imageUrl": "https://i.ebayimg.com/a.jpg"},
        "seller": {"username": "kettle_seller"},
        "conditionId": "3000",
        "shippingOptions": [
            {"shippingCostType": "CALCULATED"},
            {"shippingCost": {"value": "7.50", "currency": "GBP"}},
            {"shippingCost": {"value": "3.20", "currency": "GBP"}},
            {"shippingCost": {"value": "1.00", "currency": "USD"}},
        ],
    }
    information = EbayRetailer().parse_product_page(json.dumps(listing), LocaleCode.UNITED_KINGDOM)
    assert (information.image_url, information.seller) == ("https://i.ebayimg.com/a.jpg", "kettle_seller")
    assert (information.condition, information.delivery_cost) == (ItemCondition.USED, 3.2)


@pytest.mark.parametrize(
    ("condition_identifier", "expected"),
    [
        ("1000", ItemCondition.NEW),
        ("1500", ItemCondition.OPEN_BOX),
        ("2500", ItemCondition.REFURBISHED),
        ("2750", ItemCondition.USED),
        ("7000", ItemCondition.DAMAGED),
        (None, None),
    ],
)
def test_ebay_conditions(condition_identifier: str | None, expected: ItemCondition | None) -> None:
    listing = _ebay_listing("19.99") | {"conditionId": condition_identifier}
    information = EbayRetailer().parse_product_page(json.dumps(listing), LocaleCode.UNITED_KINGDOM)
    assert information.condition is expected


def test_kroger_picture() -> None:
    product = json.loads(_kroger_product(3.49, 0))
    product["data"]["images"] = [
        {"perspective": "back", "sizes": [{"size": "xlarge", "url": "https://k.example/back.jpg"}]},
        {
            "perspective": "front",
            "sizes": [
                {"size": "small", "url": "https://k.example/small.jpg"},
                {"size": "large", "url": "https://k.example/large.jpg"},
            ],
        },
    ]
    information = KrogerRetailer().parse_product_page(json.dumps(product), LocaleCode.UNITED_STATES)
    assert information.image_url == "https://k.example/large.jpg"


def test_etsy_picture_and_shop() -> None:
    listing = json.loads(_etsy_listing()) | {
        "images": [{"url_570xN": "https://i.etsystatic.com/a.jpg"}],
        "shop": {"shop_name": "MugShop"},
    }
    information = EtsyRetailer().parse_product_page(json.dumps(listing), LocaleCode.GLOBAL)
    assert (information.image_url, information.seller) == ("https://i.etsystatic.com/a.jpg", "MugShop")


def _kroger_product(regular: float, promotional: float, stock_level: str = "HIGH") -> str:
    return json.dumps(
        {
            "data": {
                "productId": "0001111041700",
                "description": "Kroger 2% Milk",
                "items": [
                    {"price": {"regular": regular, "promo": promotional}, "inventory": {"stockLevel": stock_level}}
                ],
            }
        }
    )


def test_kroger_uses_promotional_price_when_lower() -> None:
    information = KrogerRetailer().parse_product_page(_kroger_product(3.49, 2.99), LocaleCode.UNITED_STATES)
    assert (information.price, information.available, information.product_name) == (2.99, True, "Kroger 2% Milk")


def test_kroger_ignores_promotional_price_of_zero() -> None:
    information = KrogerRetailer().parse_product_page(_kroger_product(3.49, 0), LocaleCode.UNITED_STATES)
    assert information.price == 3.49


def test_kroger_out_of_stock() -> None:
    information = KrogerRetailer().parse_product_page(
        _kroger_product(3.49, 0, "TEMPORARILY_OUT_OF_STOCK"), LocaleCode.UNITED_STATES
    )
    assert information.available is False


def test_kroger_product_without_store_price() -> None:
    """Without a store, Kroger returns the product but no price."""
    body = json.dumps({"data": {"productId": "0001111041700", "description": "Milk", "items": [{}]}})
    information = KrogerRetailer().parse_product_page(body, LocaleCode.UNITED_STATES)
    assert information.price is None
    assert information.available is False


def _etsy_listing(state: str = "active", quantity: int = 3) -> str:
    return json.dumps(
        {
            "listing_id": 1234567890,
            "title": "Handmade mug &#39;blue&#39;",
            "state": state,
            "quantity": quantity,
            "price": {"amount": 2550, "divisor": 100, "currency_code": "GBP"},
        }
    )


def test_etsy_reads_listing() -> None:
    information = EtsyRetailer().parse_product_page(_etsy_listing(), LocaleCode.GLOBAL)
    assert (information.price, information.currency, information.available) == (25.5, "GBP", True)
    assert information.product_name == "Handmade mug 'blue'"


@pytest.mark.parametrize(("state", "quantity"), [("sold_out", 3), ("active", 0), ("expired", 1)])
def test_etsy_unavailable_listing(state: str, quantity: int) -> None:
    assert EtsyRetailer().parse_product_page(_etsy_listing(state, quantity), LocaleCode.GLOBAL).available is False


# ----------------------------------------------------------------------
# Requests, against a local stand-in for each API
# ----------------------------------------------------------------------


class FakeApi:
    """A local web server answering like the shops' APIs, recording each request."""

    def __init__(self) -> None:
        self.requests: list[web.Request] = []
        self.tokens_issued = 0
        #: The form sent with each token request.
        self.token_forms: list[dict[str, str]] = []
        #: Status codes to answer with instead of the normal response, by path.
        self.failures: dict[str, tuple[int, str]] = {}
        self.server: TestServer | None = None

    @property
    def address(self) -> str:
        assert self.server is not None
        return f"http://localhost:{self.server.port}"

    async def _handle(self, request: web.Request) -> web.Response:
        self.requests.append(request)
        if request.path in self.failures:
            status, body = self.failures[request.path]
            return web.Response(status=status, text=body)
        if request.path.endswith("/oauth2/token"):
            self.token_forms.append({key: str(value) for key, value in (await request.post()).items()})
            authorization = request.headers.get("Authorization", "")
            if authorization != aiohttp.BasicAuth("client", "secret").encode():
                return web.Response(status=401, text='{"error": "invalid_client"}')
            self.tokens_issued += 1
            return web.json_response({"access_token": f"token{self.tokens_issued}", "expires_in": 7200})
        return self._answer(request)

    def _answer(self, request: web.Request) -> web.Response:
        path = request.path
        if path == "/buy/browse/v1/item/get_item_by_legacy_id":
            if request.query["legacy_item_id"] == "222222222222" and "legacy_variation_id" not in request.query:
                return web.json_response({"errors": [{"errorId": 11006}]}, status=400)
            if request.query["legacy_item_id"] == "333333333333":
                return web.json_response({"errors": [{"errorId": 11001}]}, status=404)
            return web.json_response(_ebay_listing("19.99"))
        if path == "/buy/browse/v1/item/get_items_by_item_group":
            return web.json_response({"items": [_ebay_listing("12.99"), _ebay_listing("10.99")]})
        if path == "/v1/products/6447384.json":
            if request.query.get("apiKey") != "key":
                return web.Response(status=403, text="<h1>Developer Inactive</h1>")
            return web.json_response({"sku": 6447384, "salePrice": 99.99, "onlineAvailability": True})
        if path == "/v1/products/0001111041700":
            if request.query.get("filter.locationId") != "01400330":
                return web.json_response({"errors": {"reason": "Field 'locationId' is invalid"}}, status=400)
            return web.Response(text=_kroger_product(3.49, 2.99), content_type="application/json")
        if path == "/v3/application/listings/1234567890":
            if request.headers.get("x-api-key") != "keystring:shared":
                return web.json_response({"error": "Invalid API key"}, status=403)
            return web.Response(text=_etsy_listing(), content_type="application/json")
        return web.Response(status=404)


@pytest.fixture
async def fake_api(socket_enabled):
    """Start the stand-in API. ``socket_enabled`` lifts the test plugin's network block."""
    api = FakeApi()
    application = web.Application()
    application.router.add_route("*", "/{tail:.*}", api._handle)
    api.server = TestServer(application)
    await api.server.start_server()
    async with aiohttp.ClientSession() as session:
        yield api, session
    await api.server.close()


async def test_ebay_token_is_requested_once_and_reused(fake_api) -> None:
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    first = await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "123456789012")
    await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "123456789012")
    assert retailer.parse_product_page(first, LocaleCode.UNITED_KINGDOM).price == 19.99
    assert api.tokens_issued == 1
    item_request = api.requests[1]
    assert item_request.headers["X-EBAY-C-MARKETPLACE-ID"] == "EBAY_GB"
    assert item_request.headers["Authorization"] == "Bearer token1"


async def test_ebay_listing_with_options_falls_back_to_item_group(fake_api) -> None:
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    body = await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_STATES, "222222222222")
    assert api.requests[-1].path == "/buy/browse/v1/item/get_items_by_item_group"
    assert retailer.parse_product_page(body, LocaleCode.UNITED_STATES).price == 10.99


async def test_ebay_option_is_requested(fake_api) -> None:
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "222222222222-444")
    assert api.requests[-1].query["legacy_variation_id"] == "444"


async def test_ebay_missing_listing(fake_api) -> None:
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    with pytest.raises(ApiItemNotFoundError):
        await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "333333333333")


async def test_ebay_wrong_keys(fake_api) -> None:
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    with pytest.raises(ApiKeysRejectedError):
        await retailer.async_validate_api_keys(session, {"client_id": "client", "client_secret": "wrong"})


async def test_withdrawn_token_is_renewed_once(fake_api) -> None:
    """A token refused with 401 is replaced and the request sent again."""
    api, session = fake_api
    retailer = EbayRetailer()
    retailer.api_address = api.address
    await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "123456789012")
    api.failures["/buy/browse/v1/item/get_item_by_legacy_id"] = (401, "")
    with pytest.raises(ApiKeysRejectedError):
        await retailer.async_fetch_product_data(session, EBAY_KEYS, LocaleCode.UNITED_KINGDOM, "123456789012")
    assert api.tokens_issued == 2


async def test_best_buy_requests(fake_api) -> None:
    api, session = fake_api
    retailer = BestBuyRetailer()
    retailer.api_address = api.address
    body = await retailer.async_fetch_product_data(session, BEST_BUY_KEYS, LocaleCode.UNITED_STATES, "6447384")
    assert retailer.parse_product_page(body, LocaleCode.UNITED_STATES).price == 99.99

    with pytest.raises(ApiKeysRejectedError) as rejected:
        await retailer.async_fetch_product_data(session, {"api_key": "wrong"}, LocaleCode.UNITED_STATES, "6447384")
    assert rejected.value.field == "api_key"

    api.failures["/v1/products/6447384.json"] = (403, "<h1>Over Quota</h1>")
    with pytest.raises(ApiError) as over_quota:
        await retailer.async_fetch_product_data(session, BEST_BUY_KEYS, LocaleCode.UNITED_STATES, "6447384")
    assert not isinstance(over_quota.value, ApiKeysRejectedError)


async def test_kroger_requests_the_store(fake_api) -> None:
    api, session = fake_api
    retailer = KrogerRetailer()
    retailer.api_address = api.address
    body = await retailer.async_fetch_product_data(session, KROGER_KEYS, LocaleCode.UNITED_STATES, "0001111041700")
    assert retailer.parse_product_page(body, LocaleCode.UNITED_STATES).price == 2.99
    assert api.requests[0].path == "/v1/connect/oauth2/token"
    assert api.token_forms == [{"grant_type": "client_credentials", "scope": "product.compact"}]

    with pytest.raises(ApiKeysRejectedError) as rejected:
        await retailer.async_fetch_product_data(
            session, {**KROGER_KEYS, "location_id": "x"}, LocaleCode.UNITED_STATES, "0001111041700"
        )
    assert rejected.value.field == "location_id"


async def test_etsy_sends_keystring_and_secret(fake_api) -> None:
    api, session = fake_api
    retailer = EtsyRetailer()
    retailer.api_address = api.address
    body = await retailer.async_fetch_product_data(session, ETSY_KEYS, LocaleCode.GLOBAL, "1234567890")
    assert retailer.parse_product_page(body, LocaleCode.GLOBAL).price == 25.5
    with pytest.raises(ApiKeysRejectedError):
        await retailer.async_fetch_product_data(
            session, {**ETSY_KEYS, "shared_secret": "x"}, LocaleCode.GLOBAL, "1234567890"
        )


async def test_unreachable_api(fake_api) -> None:
    _, session = fake_api
    retailer = EtsyRetailer()
    retailer.api_address = "http://localhost:1"
    with pytest.raises(ApiError):
        await retailer.async_validate_api_keys(session, ETSY_KEYS)


# ----------------------------------------------------------------------
# Through the scraper
# ----------------------------------------------------------------------


async def test_scraper_reads_api_retailer(fake_api) -> None:
    api, _ = fake_api
    retailer = EtsyRetailer()
    retailer.api_address = api.address
    scraper = Scraper()
    try:
        url = retailer.build_item_url("1234567890", LocaleCode.GLOBAL)
        product_page = await scraper.async_fetch_and_parse_product_page(
            retailer, LocaleCode.GLOBAL, url, api_keys=ETSY_KEYS
        )
        assert product_page.information.price == 25.5

        with pytest.raises(MissingApiKeysError):
            await scraper.async_fetch_and_parse_product_page(retailer, LocaleCode.GLOBAL, url)
        with pytest.raises(ApiKeysRejectedScraperError):
            await scraper.async_fetch_and_parse_product_page(
                retailer, LocaleCode.GLOBAL, url, api_keys={**ETSY_KEYS, "api_key": "x"}
            )
        with pytest.raises(ItemNotFoundError):
            await scraper.async_fetch_and_parse_product_page(
                retailer, LocaleCode.GLOBAL, retailer.build_item_url("999", LocaleCode.GLOBAL), api_keys=ETSY_KEYS
            )
    finally:
        await scraper.async_close()
