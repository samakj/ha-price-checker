"""Tests for the shared scraper, using a local web server as the shop."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestServer
import pytest

from custom_components.price_checker.const import (
    NAVIGATION_DELAY_MAXIMUM_SECONDS,
    NAVIGATION_DELAY_MINIMUM_SECONDS,
)
from custom_components.price_checker.retailers.base import (
    Currency,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
    RetailerLocale,
)
from custom_components.price_checker.scraper import (
    ItemNotFoundError,
    Scraper,
    SiteBlockedError,
    UnreadableProductPageError,
)


class LocalRetailer(Retailer):
    """A retailer whose shop is the local test server."""

    name = "local"
    display_name = "Local"
    item_identifier_description = "Any word."
    blocked_page_markers = ("robot check",)

    def __init__(self, port: int) -> None:
        # Each test server has its own port, so each instance has its own locales.
        locale = RetailerLocale(LocaleCode.UNITED_KINGDOM, f"localhost:{port}", Currency.BRITISH_POUND, "en-GB")
        self.locales = {locale.code: locale}  # type: ignore[misc]

    def build_home_page_url(self, locale_code: LocaleCode) -> str:
        return f"http://{self.locales[locale_code].host_name}/"

    def build_item_url(self, item_identifier: str, locale_code: LocaleCode) -> str:
        return f"http://{self.locales[locale_code].host_name}/item/{item_identifier}"

    def extract_item_identifier(self, path: str) -> str | None:
        return path.removeprefix("/item/") or None

    def parse_product_page(
        self, html: str, locale_code: LocaleCode, item_identifier: str | None = None
    ) -> ProductInformation:
        if "unreadable" in html:
            raise ProductPageParseError("No product here")
        return ProductInformation(price=1.0, currency="GBP", available=True)


@pytest.fixture
async def shop(socket_enabled):
    """Start a fake shop on this machine that records every request it receives.

    ``socket_enabled`` lifts the Home Assistant test plugin's network block.
    """
    requests: list[web.Request] = []
    behaviour = {"blocked": False}

    async def home(request: web.Request) -> web.Response:
        requests.append(request)
        response = web.Response(text="<html>home</html>", content_type="text/html")
        response.set_cookie("visitor", "abc")
        return response

    async def item(request: web.Request) -> web.Response:
        requests.append(request)
        if request.match_info["name"] == "missing":
            return web.Response(status=404)
        if behaviour["blocked"]:
            return web.Response(text="robot check", content_type="text/html")
        return web.Response(text=f"<html>{request.match_info['name']}</html>", content_type="text/html")

    application = web.Application()
    application.router.add_get("/", home)
    application.router.add_get("/item/{name}", item)
    server = TestServer(application)
    await server.start_server()
    yield server, requests, behaviour
    await server.close()


async def test_session_is_warmed_up_shared_and_paced(shop):
    """The home page is visited first, then items share cookies and wait their turn."""
    server, requests, _ = shop
    retailer = LocalRetailer(server.port)
    scraper = Scraper()
    sleep = AsyncMock()
    try:
        with patch("custom_components.price_checker.scraper.asyncio.sleep", sleep):
            first = await scraper.async_fetch_page(
                retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("first", LocaleCode.UNITED_KINGDOM)
            )
            second = await scraper.async_fetch_page(
                retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("second", LocaleCode.UNITED_KINGDOM)
            )
    finally:
        await scraper.async_close()

    assert "first" in first
    assert "second" in second
    assert [request.path for request in requests] == ["/", "/item/first", "/item/second"]

    # The home page is loaded as if typed in; later pages carry a referer.
    assert "Referer" not in requests[0].headers
    assert requests[1].headers["Referer"].endswith("/")
    assert requests[2].headers["Referer"].endswith("/item/first")
    assert requests[2].headers["Sec-Fetch-Site"] == "same-origin"

    # The same session (cookies and browser identity) is used throughout.
    assert requests[1].cookies["visitor"] == "abc"
    assert requests[2].cookies["visitor"] == "abc"
    assert len({request.headers["User-Agent"] for request in requests}) == 1
    assert requests[0].headers["Accept-Language"] == "en-GB"

    # One warm up pause, then a navigation pause before the second item.
    assert sleep.await_count == 2
    navigation_pause = sleep.await_args_list[1].args[0]
    assert navigation_pause <= NAVIGATION_DELAY_MAXIMUM_SECONDS
    assert navigation_pause >= NAVIGATION_DELAY_MINIMUM_SECONDS - 5  # Less the time already spent.


async def test_block_pauses_site_and_drops_session(shop):
    """A bot check page stops all requests to the site for a while."""
    server, requests, behaviour = shop
    retailer = LocalRetailer(server.port)
    scraper = Scraper()
    behaviour["blocked"] = True
    try:
        with patch("custom_components.price_checker.scraper.asyncio.sleep", AsyncMock()):
            with pytest.raises(SiteBlockedError) as raised:
                await scraper.async_fetch_page(
                    retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("first", LocaleCode.UNITED_KINGDOM)
                )
            # The error names the refused page and keeps the response.
            assert "/item/first" in str(raised.value)
            assert raised.value.html == "robot check"
            request_count = len(requests)
            behaviour["blocked"] = False
            with pytest.raises(SiteBlockedError, match="pausing"):
                await scraper.async_fetch_page(
                    retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("first", LocaleCode.UNITED_KINGDOM)
                )
    finally:
        await scraper.async_close()

    # The second attempt did not reach the shop at all.
    assert len(requests) == request_count


async def test_missing_item(shop):
    """A 404 is reported as a missing item, not as a block."""
    server, _, _ = shop
    retailer = LocalRetailer(server.port)
    scraper = Scraper()
    try:
        with (
            patch("custom_components.price_checker.scraper.asyncio.sleep", AsyncMock()),
            pytest.raises(ItemNotFoundError),
        ):
            await scraper.async_fetch_page(
                retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("missing", LocaleCode.UNITED_KINGDOM)
            )
    finally:
        await scraper.async_close()


async def test_fetch_and_parse_product_page(shop):
    """One call fetches, checks and parses the page."""
    server, _, _ = shop
    retailer = LocalRetailer(server.port)
    scraper = Scraper(wait_between_pages=False)
    try:
        product_page = await scraper.async_fetch_and_parse_product_page(
            retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("kettle", LocaleCode.UNITED_KINGDOM)
        )
        assert product_page.information == ProductInformation(price=1.0, currency="GBP", available=True)
        assert "kettle" in product_page.html

        # A page the retailer cannot read is reported with the page attached.
        with pytest.raises(UnreadableProductPageError, match="No product here") as raised:
            await scraper.async_fetch_and_parse_product_page(
                retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("unreadable", LocaleCode.UNITED_KINGDOM)
            )
        assert raised.value.html is not None
        assert "unreadable" in raised.value.html

        # Blocks are still detected before parsing.
        with pytest.raises(ItemNotFoundError):
            await scraper.async_fetch_and_parse_product_page(
                retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("missing", LocaleCode.UNITED_KINGDOM)
            )
    finally:
        await scraper.async_close()


async def test_pauses_use_the_wait_function(shop):
    """Every pause goes through the wait function, with its reason."""
    server, _, _ = shop
    retailer = LocalRetailer(server.port)
    pauses: list[tuple[float, str]] = []

    async def record_pause(seconds: float, reason: str) -> None:
        pauses.append((seconds, reason))

    scraper = Scraper(wait_function=record_pause)
    try:
        await scraper.async_fetch_page(
            retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("first", LocaleCode.UNITED_KINGDOM)
        )
        await scraper.async_fetch_page(
            retailer, LocaleCode.UNITED_KINGDOM, retailer.build_item_url("second", LocaleCode.UNITED_KINGDOM)
        )
    finally:
        await scraper.async_close()

    assert [reason for _, reason in pauses] == [
        "after the home page, before the product page",
        "before the next page",
    ]
    assert all(seconds > 0 for seconds, _ in pauses)
