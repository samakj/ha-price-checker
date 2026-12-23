"""Base classes for retailers read through the shop's own API.

Most retailers are read from their product pages (see ``base.py``). Some
shops block that but offer an official API (programming interface) instead.
Their retailers extend ``ApiRetailer``:

* the user gets keys from the shop and enters them once; the integration
  saves them and passes them in as ``api_keys``;
* ``async_fetch_product_data`` asks the API about one item and returns the
  response body (JSON text);
* ``parse_product_page`` reads that body, as page retailers read HTML. This
  keeps saving and re-reading responses with the command line tool working
  the same way for both kinds of retailer.

API requests are sent as what they are. None of the browser imitation in
``scraper.py`` is used, and there are no pauses between requests: each API
sets its own limits, which are far above what a price tracker needs.

Like ``base.py``, this module does not import Home Assistant.
"""

from __future__ import annotations

from abc import abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass
import json
import time
from typing import Any, ClassVar

import aiohttp

from .base import LocaleCode, ProductPageParseError, Retailer

#: The values a user entered for a retailer, keyed by ``ApiKeyField.key``.
type ApiKeys = Mapping[str, str]

#: A token is renewed this long (seconds) before the API says it expires.
_TOKEN_RENEWAL_MARGIN_SECONDS = 60


@dataclass(frozen=True)
class ApiKeyField:
    """One value the user must enter for a retailer, for example a client ID.

    ``key`` names the value in the saved settings and in the form. Form
    labels come from ``strings.json``, so a new key also needs a label there.
    ``secret`` values are shown as password fields and are never shown again
    once saved.
    """

    key: str
    secret: bool


class ApiError(Exception):
    """A request to a shop's API failed."""


class ApiKeysRejectedError(ApiError):
    """The API refused the keys.

    ``field`` is the key of the value at fault, when the API says which one.
    """

    def __init__(self, message: str, field: str | None = None) -> None:
        """Keep the field at fault, if known, alongside the message."""
        super().__init__(message)
        self.field = field


class ApiItemNotFoundError(ApiError):
    """The API says the item does not exist."""


class ApiRetailer(Retailer):
    """Base class for retailers read through an API.

    Subclasses set the usual ``Retailer`` attributes (the product page
    address is still used to recognise pasted links and as the item's link)
    and also:

    - ``api_key_fields``: the values the user must enter;
    - ``api_key_instructions``: where to get them, shown in the form;

    and implement ``async_fetch_product_data``, ``async_validate_api_keys``,
    ``parse_product_page`` (reading the API's response), ``build_item_url``
    and ``extract_item_identifier``.
    """

    requires_api_keys = True

    #: The values the user must enter, in the order they are asked for.
    api_key_fields: ClassVar[tuple[ApiKeyField, ...]]

    #: Explains where to get the keys. Shown above the form.
    api_key_instructions: ClassVar[str]

    @abstractmethod
    async def async_fetch_product_data(
        self, session: aiohttp.ClientSession, api_keys: ApiKeys, locale_code: LocaleCode, item_identifier: str
    ) -> str:
        """Ask the API about one item and return the response body.

        Raise ``ApiKeysRejectedError``, ``ApiItemNotFoundError`` or
        ``ApiError`` when the request fails.
        """

    @abstractmethod
    async def async_validate_api_keys(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> None:
        """Make one cheap request to check the keys work.

        Raise ``ApiKeysRejectedError`` when they do not, or ``ApiError`` when
        the API could not be reached.
        """

    # ------------------------------------------------------------------
    # Helpers for subclasses
    # ------------------------------------------------------------------

    async def async_send(
        self,
        session: aiohttp.ClientSession,
        method: str,
        url: str,
        **request_arguments: Any,
    ) -> tuple[int, str]:
        """Send one request and return its status and body.

        Network failures become ``ApiError``. The address is not included in
        the message, because some APIs take the key in the address.
        """
        try:
            async with session.request(method, url, **request_arguments) as response:
                return response.status, await response.text(errors="replace")
        except (aiohttp.ClientError, TimeoutError) as error:
            raise ApiError(f"Could not reach the {self.display_name} API: {error or type(error).__name__}") from error

    def raise_for_status(self, status: int, body: str) -> None:
        """Turn an error status into the matching ``ApiError``.

        Subclasses override this when their API reports errors differently.
        """
        if status in (401, 403):
            raise ApiKeysRejectedError(f"The {self.display_name} API rejected the saved keys (status {status})")
        if status == 404:
            raise ApiItemNotFoundError(f"The {self.display_name} API says the item does not exist (status 404)")
        if status == 429:
            raise ApiError(f"The {self.display_name} API's request limit was reached; the next check will try again")
        if status >= 400:
            raise ApiError(f"The {self.display_name} API returned status {status}: {body[:200]}")


class ClientCredentialsApiRetailer(ApiRetailer):
    """An API that takes a client ID and secret and hands out short-lived tokens.

    This is the OAuth 2 "client credentials" flow, used by eBay and Kroger.
    Tokens are kept until shortly before they expire, so most checks need
    one request. Subclasses set ``api_address``, ``token_path`` and
    ``token_scope``, and their ``api_key_fields`` must include
    ``client_id`` and ``client_secret``.
    """

    #: Start of every API address, for example ``https://api.ebay.com``.
    #: A plain attribute, so tests can point an instance at a local server.
    api_address: str

    #: Path of the token request, for example ``/identity/v1/oauth2/token``.
    token_path: ClassVar[str]

    #: The permission the token is requested for.
    token_scope: ClassVar[str]

    def __init__(self) -> None:
        """Start with no tokens."""
        # Client ID -> (token, ``time.monotonic()`` value when it stops being used).
        self._tokens: dict[str, tuple[str, float]] = {}

    async def async_get_token(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> str:
        """Return a valid token, requesting a new one when needed."""
        client_identifier = api_keys["client_id"]
        cached = self._tokens.get(client_identifier)
        if cached is not None and cached[1] > time.monotonic():
            return cached[0]

        status, body = await self.async_send(
            session,
            "POST",
            f"{self.api_address}{self.token_path}",
            auth=aiohttp.BasicAuth(client_identifier, api_keys["client_secret"]),
            data={"grant_type": "client_credentials", "scope": self.token_scope},
            headers={"Accept": "application/json"},
        )
        if status in (400, 401, 403):
            raise ApiKeysRejectedError(f"The {self.display_name} API rejected the client ID or client secret")
        self.raise_for_status(status, body)
        try:
            response = json.loads(body)
            token = str(response["access_token"])
            lifetime = float(response.get("expires_in", 1800))
        except (ValueError, KeyError, TypeError) as error:
            raise ApiError(f"The {self.display_name} API sent an unexpected token response") from error

        self._tokens[client_identifier] = (token, time.monotonic() + lifetime - _TOKEN_RENEWAL_MARGIN_SECONDS)
        return token

    async def async_send_with_token(
        self,
        session: aiohttp.ClientSession,
        api_keys: ApiKeys,
        url: str,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> tuple[int, str]:
        """Send a GET request with a token, renewing it once if it was refused."""
        for attempt in range(2):
            token = await self.async_get_token(session, api_keys)
            status, body = await self.async_send(
                session,
                "GET",
                url,
                params=params,
                headers={"Accept": "application/json", **(headers or {}), "Authorization": f"Bearer {token}"},
            )
            if status != 401 or attempt == 1:
                return status, body
            # The token may have been withdrawn early: forget it and try once more.
            self._tokens.pop(api_keys["client_id"], None)
        raise AssertionError("unreachable")

    async def async_validate_api_keys(self, session: aiohttp.ClientSession, api_keys: ApiKeys) -> None:
        """Check the client ID and secret by requesting a token."""
        self._tokens.pop(api_keys["client_id"], None)
        await self.async_get_token(session, api_keys)


def load_json(text: str, retailer_name: str) -> Any:
    """Parse an API response, raising ``ProductPageParseError`` if it is not JSON."""
    try:
        return json.loads(text)
    except ValueError as error:
        raise ProductPageParseError(f"The {retailer_name} API response is not JSON") from error


def parse_amount(value: Any) -> float | None:
    """Return a price given as a number or a string of digits, or ``None``."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
