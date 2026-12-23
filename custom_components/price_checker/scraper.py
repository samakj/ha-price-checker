"""Fetches product pages while behaving like a single, patient shopper per site.

There is one ``Scraper`` for the whole integration. It keeps one
``SiteState`` per (retailer, locale) pair, for example ``amazon``/``de``.
All items on that site share the site's browsing session (cookies, browser
identity and the page last visited), and requests to that site are made one
at a time with a random pause between them, as if a person was clicking from
one product page to the next.

Different sites are independent of each other and can be fetched at the same
time.

The techniques used to avoid being mistaken for a bot are described in
``docs/avoiding_detection.md``.

Retailers read through the shop's API (``ApiRetailer``) take a different
path: their requests go straight to the API with the user's keys, with no
browsing session, browser identity or pauses.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
import logging
import random
import time
from urllib.parse import urlparse

import aiohttp
from homeassistant.util.ssl import get_default_context

from .browser_profiles import BrowserProfile, choose_browser_profile
from .const import (
    BLOCKED_COOLDOWN_INITIAL_SECONDS,
    BLOCKED_COOLDOWN_MAXIMUM_SECONDS,
    NAVIGATION_DELAY_MAXIMUM_SECONDS,
    NAVIGATION_DELAY_MINIMUM_SECONDS,
    REQUEST_TIMEOUT_SECONDS,
    SESSION_IDLE_LIMIT_SECONDS,
    SESSION_REQUEST_LIMIT_MAXIMUM,
    SESSION_REQUEST_LIMIT_MINIMUM,
    WARM_UP_DELAY_MAXIMUM_SECONDS,
    WARM_UP_DELAY_MINIMUM_SECONDS,
)
from .retailers import (
    ApiError,
    ApiItemNotFoundError,
    ApiKeys,
    ApiKeysRejectedError,
    ApiRetailer,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
)

_LOGGER = logging.getLogger(__name__)

_BLOCKED_STATUS_CODES = frozenset({403, 429, 503})


def _supported_content_encodings() -> str:
    """Advertise Brotli only when aiohttp can actually decode it."""
    try:
        import brotli  # noqa: F401, PLC0415
    except ImportError:
        try:
            import brotlicffi  # noqa: F401, PLC0415
        except ImportError:
            return "gzip, deflate"
    return "gzip, deflate, br"


_ACCEPT_ENCODING = _supported_content_encodings()


class ScraperError(Exception):
    """A product page could not be fetched.

    ``html`` holds the response the site sent, when there was one, so it can
    be saved and looked at.
    """

    def __init__(self, message: str, html: str | None = None) -> None:
        """Keep the response, if any, alongside the message."""
        super().__init__(message)
        self.html = html


class SiteBlockedError(ScraperError):
    """The site refused the request or showed a bot check page."""


class ItemNotFoundError(ScraperError):
    """The site says the product page does not exist."""


class UnreadableProductPageError(ScraperError):
    """The page loaded, but the retailer could not read a product from it."""


class MissingApiKeysError(ScraperError):
    """The retailer is read through an API, and no keys are saved for it."""


class ApiKeysRejectedScraperError(ScraperError):
    """The retailer's API refused the saved keys."""


@dataclass(frozen=True)
class ProductPage:
    """A fetched product page and what was read from it."""

    html: str
    information: ProductInformation


@dataclass
class BrowsingSession:
    """One simulated browser visit to a site.

    It is replaced after ``request_limit`` requests, after being idle for
    too long, or after the site blocks it.
    """

    client_session: aiohttp.ClientSession
    browser_profile: BrowserProfile
    request_limit: int
    request_count: int = 0
    warmed_up: bool = False
    last_url: str | None = None
    last_request_time: float | None = None  # ``time.monotonic()`` value

    def is_worn_out(self, now: float) -> bool:
        """Return ``True`` when this session should be replaced."""
        if self.request_count >= self.request_limit:
            return True
        return self.last_request_time is not None and now - self.last_request_time > SESSION_IDLE_LIMIT_SECONDS


@dataclass
class SiteState:
    """Everything the scraper remembers about one site."""

    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    session: BrowsingSession | None = None
    blocked_until: float = 0.0  # ``time.monotonic()`` value
    consecutive_blocks: int = 0


#: Called for every pause with its length in seconds and a short reason,
#: for example ``"before the next page"``. Must return once that time has
#: passed.
type WaitFunction = Callable[[float, str], Awaitable[None]]


async def _async_sleep(seconds: float, reason: str) -> None:
    """The default wait function: pause silently."""
    await asyncio.sleep(seconds)


class Scraper:
    """Shared page fetcher used by every item."""

    def __init__(self, wait_between_pages: bool = True, wait_function: WaitFunction = _async_sleep) -> None:
        """Create a scraper with no open sessions.

        Both arguments exist only for the command line tool
        (``scripts/check_price.py``); the integration uses the defaults.

        ``wait_between_pages=False`` skips the warm up and navigation pauses.

        ``wait_function`` performs each pause, so the caller can show a
        countdown while it runs.
        """
        self._sites: dict[tuple[str, LocaleCode], SiteState] = {}
        self._random = random.Random()
        self._wait_between_pages = wait_between_pages
        self._wait_function = wait_function
        self._api_session: aiohttp.ClientSession | None = None

    async def async_fetch_page(self, retailer: Retailer, locale_code: LocaleCode, url: str) -> str:
        """Return the HTML of ``url``, waiting for the site's turn first.

        Raises ``SiteBlockedError`` while the site is cooling down after a
        block, ``ItemNotFoundError`` for a missing page and ``ScraperError``
        for any other failure.
        """
        site = self._sites.setdefault((retailer.name, locale_code), SiteState())
        async with site.lock:
            remaining_cooldown = site.blocked_until - time.monotonic()
            if remaining_cooldown > 0:
                raise SiteBlockedError(
                    f"{retailer.display_name} ({locale_code}) blocked recent requests; "
                    f"pausing for another {remaining_cooldown / 60:.0f} minutes"
                )

            session = await self._async_get_session(site)
            try:
                if not session.warmed_up:
                    await self._async_warm_up(retailer, locale_code, session)
                else:
                    await self._async_wait_before_navigating(session)
                html = await self._async_request(retailer, locale_code, session, url)
            except SiteBlockedError:
                await self._async_handle_block(retailer, locale_code, site)
                raise

            site.consecutive_blocks = 0
            return html

    async def async_fetch_and_parse_product_page(
        self, retailer: Retailer, locale_code: LocaleCode, url: str, api_keys: ApiKeys | None = None
    ) -> ProductPage:
        """Fetch a product page, check it, and read the product from it.

        For a retailer read through an API, ``api_keys`` are the user's keys
        and the API is asked instead (see ``_async_fetch_from_api``).

        This is ``async_fetch_page`` followed by the retailer's
        ``parse_product_page``, in one call:

        1. waits for the site's turn and loads the page (see
           ``async_fetch_page``);
        2. checks the response is not a block, a missing page or an error;
        3. parses it in a worker thread, because parsing a large page would
           otherwise hold up everything else running on the event loop.

        Raises ``SiteBlockedError``, ``ItemNotFoundError`` or
        ``UnreadableProductPageError``, all of which are ``ScraperError``.
        """
        # The item identifier lets the retailer pick the right variant on
        # pages that list several; it is read back from the address.
        parsed_url = retailer.parse_url(url)
        item_identifier = parsed_url[1] if parsed_url else None
        if isinstance(retailer, ApiRetailer):
            if item_identifier is None:
                raise ScraperError(f"{url} is not a {retailer.display_name} product address")
            html = await self._async_fetch_from_api(retailer, locale_code, item_identifier, api_keys)
        else:
            html = await self.async_fetch_page(retailer, locale_code, url)
        try:
            information = await asyncio.get_running_loop().run_in_executor(
                None, retailer.parse_product_page, html, locale_code, item_identifier
            )
        except ProductPageParseError as error:
            raise UnreadableProductPageError(str(error), html) from error
        return ProductPage(html=html, information=information)

    async def _async_fetch_from_api(
        self, retailer: ApiRetailer, locale_code: LocaleCode, item_identifier: str, api_keys: ApiKeys | None
    ) -> str:
        """Ask the retailer's API about the item and return the response body.

        Raises ``MissingApiKeysError``, ``ApiKeysRejectedScraperError``,
        ``ItemNotFoundError`` or ``ScraperError``.
        """
        if not api_keys:
            raise MissingApiKeysError(
                f"No {retailer.display_name} API keys are saved. Add them in Price Checker: "
                "Add entry, then 'Save or change a retailer's API keys'"
            )
        if self._api_session is None or self._api_session.closed:
            self._api_session = aiohttp.ClientSession(
                connector=aiohttp.TCPConnector(ssl=get_default_context()),
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
            )
        try:
            return await retailer.async_fetch_product_data(self._api_session, api_keys, locale_code, item_identifier)
        except ApiKeysRejectedError as error:
            raise ApiKeysRejectedScraperError(
                f"{error}. Change them in the {retailer.display_name} API keys entry"
            ) from error
        except ApiItemNotFoundError as error:
            raise ItemNotFoundError(str(error)) from error
        except ApiError as error:
            raise ScraperError(str(error)) from error

    async def async_close(self) -> None:
        """Close every open session. Called when Home Assistant stops."""
        if self._api_session is not None:
            await self._api_session.close()
            self._api_session = None
        for site in self._sites.values():
            if site.session is not None:
                await site.session.client_session.close()
                site.session = None

    # ------------------------------------------------------------------
    # Session handling
    # ------------------------------------------------------------------

    async def _async_get_session(self, site: SiteState) -> BrowsingSession:
        """Return the site's session, replacing it first if it is worn out."""
        if site.session is not None and site.session.is_worn_out(time.monotonic()):
            await site.session.client_session.close()
            site.session = None
        if site.session is None:
            site.session = BrowsingSession(
                client_session=aiohttp.ClientSession(
                    connector=aiohttp.TCPConnector(ssl=get_default_context()),
                    cookie_jar=aiohttp.CookieJar(),
                    timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT_SECONDS),
                ),
                browser_profile=choose_browser_profile(self._random),
                request_limit=self._random.randint(SESSION_REQUEST_LIMIT_MINIMUM, SESSION_REQUEST_LIMIT_MAXIMUM),
            )
        return site.session

    async def _async_warm_up(self, retailer: Retailer, locale_code: LocaleCode, session: BrowsingSession) -> None:
        """Visit the home page first, like a shopper arriving at the site.

        This collects the cookies a real browser would already have before
        opening a product page, and gives the product request a natural
        ``Referer``.
        """
        await self._async_request(retailer, locale_code, session, retailer.build_home_page_url(locale_code))
        session.warmed_up = True
        if self._wait_between_pages:
            await self._wait_function(
                self._random.uniform(WARM_UP_DELAY_MINIMUM_SECONDS, WARM_UP_DELAY_MAXIMUM_SECONDS),
                "after the home page, before the product page",
            )

    async def _async_wait_before_navigating(self, session: BrowsingSession) -> None:
        """Wait a random time since the previous page load on this site."""
        if session.last_request_time is None or not self._wait_between_pages:
            return
        wanted_gap = self._random.uniform(NAVIGATION_DELAY_MINIMUM_SECONDS, NAVIGATION_DELAY_MAXIMUM_SECONDS)
        elapsed = time.monotonic() - session.last_request_time
        if elapsed < wanted_gap:
            await self._wait_function(wanted_gap - elapsed, "before the next page")

    async def _async_handle_block(self, retailer: Retailer, locale_code: LocaleCode, site: SiteState) -> None:
        """Throw the session away and pause the site with exponential back off."""
        site.consecutive_blocks += 1
        cooldown = min(
            BLOCKED_COOLDOWN_INITIAL_SECONDS * 2 ** (site.consecutive_blocks - 1),
            BLOCKED_COOLDOWN_MAXIMUM_SECONDS,
        ) * self._random.uniform(0.8, 1.2)
        site.blocked_until = time.monotonic() + cooldown
        if site.session is not None:
            await site.session.client_session.close()
            site.session = None
        _LOGGER.warning(
            "%s (%s) appears to be blocking requests; pausing it for %.0f minutes",
            retailer.display_name,
            locale_code,
            cooldown / 60,
        )

    # ------------------------------------------------------------------
    # Requests
    # ------------------------------------------------------------------

    def _build_headers(
        self, retailer: Retailer, locale_code: LocaleCode, session: BrowsingSession, url: str
    ) -> dict[str, str]:
        """Build headers that match what the chosen browser would send."""
        profile = session.browser_profile
        headers = {
            "User-Agent": profile.user_agent,
            "Accept": profile.accept,
            "Accept-Language": retailer.get_locale(locale_code).accept_language,
            "Accept-Encoding": _ACCEPT_ENCODING,
            **profile.extra_headers,
        }
        if session.last_url is not None:
            headers["Referer"] = session.last_url
            same_site = urlparse(session.last_url).hostname == urlparse(url).hostname
            headers["Sec-Fetch-Site"] = "same-origin" if same_site else "cross-site"
        else:
            headers["Sec-Fetch-Site"] = "none"  # Typed into the address bar.
        return headers

    async def _async_request(
        self, retailer: Retailer, locale_code: LocaleCode, session: BrowsingSession, url: str
    ) -> str:
        """Load one page and check that it is not a block or error page."""
        headers = self._build_headers(retailer, locale_code, session, url)
        session.request_count += 1
        try:
            async with session.client_session.get(url, headers=headers, allow_redirects=True) as response:
                html = await response.text(errors="replace")
                status = response.status
                final_url = str(response.url)
        except (aiohttp.ClientError, TimeoutError) as error:
            raise ScraperError(f"Could not load {url}: {error or type(error).__name__}") from error
        finally:
            session.last_request_time = time.monotonic()

        _LOGGER.debug("Loaded %s with status %s using %s", url, status, session.browser_profile.name)

        if status in _BLOCKED_STATUS_CODES or retailer.is_blocked_page(html):
            raise SiteBlockedError(f"{retailer.display_name} refused the request for {url} (status {status})", html)
        if status == 404:
            raise ItemNotFoundError(f"{url} was not found (status 404)", html)
        if status >= 400:
            raise ScraperError(f"{url} returned status {status}", html)

        session.last_url = final_url
        return html
