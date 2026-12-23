"""Add one example item per retailer to a Home Assistant server.

Run it from the repository root, with the development environment active:

    python scripts/add_example_items.py http://homeassistant.local:8123
    python scripts/add_example_items.py http://homeassistant.local:8123 --area Test --only aldi wickes

It needs a long-lived access token of an administrator (in Home Assistant:
your profile, Security, Long-lived access tokens). The token is read from the
``HOME_ASSISTANT_TOKEN`` environment variable or asked for, and is not saved.

Each item in ``scripts/example_items.txt`` is added through the same form
steps as in the user interface, named "Test <retailer>", and its device is
put in an existing area. An item that is already there is not added again,
and is only put in the area if it has none.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import getpass
import os
from pathlib import Path
import sys
from typing import Any

import aiohttp

# Make ``custom_components`` importable when run as a script.
REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY_ROOT))

from custom_components.price_checker.const import DOMAIN  # noqa: E402
from custom_components.price_checker.retailers import LocaleCode, Retailer, get_retailer  # noqa: E402

EXAMPLE_ITEMS_FILE = REPOSITORY_ROOT / "scripts" / "example_items.txt"


class SetupError(Exception):
    """A problem that stops the script, shown without a traceback."""


@dataclass(frozen=True)
class ExampleItem:
    """One line of the example items file; the identifier may be missing."""

    retailer: Retailer
    locale_code: LocaleCode
    item_identifier: str | None

    @property
    def url(self) -> str:
        """The product page address, which is also the device's link."""
        assert self.item_identifier is not None
        return self.retailer.build_item_url(self.item_identifier, self.locale_code)


def read_example_items(only: list[str] | None = None) -> list[ExampleItem]:
    """Read the example items, or only those of the named retailers."""
    items: list[ExampleItem] = []
    for line in EXAMPLE_ITEMS_FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name, locale_code, *rest = line.split()
        if not only or name in only:
            items.append(ExampleItem(get_retailer(name), LocaleCode(locale_code), rest[0] if rest else None))
    unknown = set(only or []) - {item.retailer.name for item in items}
    if unknown:
        raise SetupError(f"No example item for: {', '.join(sorted(unknown))}")
    return items


class HomeAssistantClient:
    """The few Home Assistant requests this script needs."""

    def __init__(self, session: aiohttp.ClientSession, address: str, token: str) -> None:
        """Keep the details; ``async with`` opens and closes the connection."""
        self._session = session
        self._address = address.rstrip("/")
        self._token = token
        self._websocket: aiohttp.ClientWebSocketResponse | None = None
        self._message_number = 0

    async def __aenter__(self) -> HomeAssistantClient:
        """Open the websocket connection and sign in."""
        self._websocket = await self._session.ws_connect(f"{self._address}/api/websocket", max_msg_size=0)
        await self._websocket.receive_json()
        await self._websocket.send_json({"type": "auth", "access_token": self._token})
        if (await self._websocket.receive_json())["type"] != "auth_ok":
            await self._websocket.close()
            raise SetupError("Home Assistant did not accept the access token")
        return self

    async def __aexit__(self, *error_details: object) -> None:
        """Close the websocket connection."""
        assert self._websocket is not None
        await self._websocket.close()

    async def async_command(self, command: str, **values: Any) -> Any:
        """Send one websocket command and return its result."""
        assert self._websocket is not None
        self._message_number += 1
        await self._websocket.send_json({"id": self._message_number, "type": command, **values})
        while True:
            message = await self._websocket.receive_json()
            if message.get("id") == self._message_number and message["type"] == "result":
                break
        if not message["success"]:
            raise SetupError(f"{command} failed: {message['error']['message']}")
        return message["result"]

    async def async_flow_request(self, method: str, flow_id: str = "", **values: Any) -> dict[str, Any]:
        """Send one step of an "Add integration" form."""
        path = "/api/config/config_entries/flow" + (f"/{flow_id}" if flow_id else "")
        async with self._session.request(
            method, self._address + path, json=values or None, headers={"Authorization": f"Bearer {self._token}"}
        ) as response:
            if response.status != 200:
                text = (await response.text())[:200]
                raise SetupError(f"Home Assistant answered {response.status} to the form: {text}")
            result: dict[str, Any] = await response.json()
            return result

    async def async_add_item(self, item: ExampleItem) -> str:
        """Add an item; return ``added``, ``already there`` or why it was skipped."""
        form = await self.async_flow_request("POST", handler=DOMAIN)
        flow_id = form["flow_id"]
        await self.async_flow_request("POST", flow_id, next_step_id="from_url")
        result = await self.async_flow_request("POST", flow_id, url=item.url, name=f"Test {item.retailer.display_name}")
        if result["type"] == "create_entry":
            return "added"
        if result["type"] == "abort" and result["reason"] == "already_configured":
            return "already there"
        if result["type"] == "form":
            # Do not leave a half finished form behind.
            await self.async_flow_request("DELETE", flow_id)
            if result["step_id"] == "item_api_keys":
                return "skipped: save this retailer's API keys in Home Assistant first"
        return f"skipped: {result.get('errors') or result.get('reason') or result['type']}"


async def async_add_example_items(address: str, token: str, area_name: str, items: list[ExampleItem]) -> int:
    """Add the items and put them in the area. Returns the exit status."""
    async with (
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session,
        HomeAssistantClient(session, address, token) as client,
    ):
        areas = {area["name"].casefold(): area for area in await client.async_command("config/area_registry/list")}
        area = areas.get(area_name.casefold())
        if area is None:
            names = ", ".join(sorted(area["name"] for area in areas.values())) or "none"
            raise SetupError(f"There is no area called {area_name!r}. Areas: {names}. Nothing was added.")

        results: dict[str, str] = {}
        for item in items:
            name = item.retailer.display_name
            results[name] = await client.async_add_item(item) if item.item_identifier else "skipped: no example item"
            print(f"{name}: {results[name]}", flush=True)

        devices = {
            device["configuration_url"]: device for device in await client.async_command("config/device_registry/list")
        }
        missing: list[str] = []
        for item in items:
            name = item.retailer.display_name
            if results[name].startswith("skipped"):
                continue
            device = devices.get(item.url)
            if device is None:
                missing.append(name)
            elif device["area_id"] is None:
                await client.async_command(
                    "config/device_registry/update", device_id=device["id"], area_id=area["area_id"]
                )
            elif device["area_id"] != area["area_id"]:
                print(f"{name}: left in its current area")

    counts = [sum(result.startswith(word) for result in results.values()) for word in ("added", "already", "skipped")]
    print(f"\n{counts[0]} added, {counts[1]} already there, {counts[2]} skipped. Area: {area['name']}")
    if missing:
        print(f"No device found, so not put in the area: {', '.join(missing)}. Run the script again to retry.")
    return 1 if missing else 0


def main(argument_list: list[str] | None = None) -> int:
    """Run the script and return the exit status."""
    parser = argparse.ArgumentParser(description="Add one example item per retailer to a Home Assistant server.")
    parser.add_argument("address", help="for example http://homeassistant.local:8123")
    parser.add_argument("--area", default="Test", help="name of an existing area (default: Test)")
    parser.add_argument("--only", nargs="+", metavar="RETAILER", help="only these retailers, by name")
    arguments = parser.parse_args(argument_list)
    try:
        items = read_example_items(arguments.only)
        token = os.environ.get("HOME_ASSISTANT_TOKEN") or getpass.getpass("Long-lived access token: ")
        return asyncio.run(async_add_example_items(arguments.address, token.strip(), arguments.area, items))
    except (SetupError, aiohttp.ClientError, TimeoutError) as error:
        print(f"error: {error or type(error).__name__}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
