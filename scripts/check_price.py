"""Command line tool for trying out retailers without Home Assistant running.

It uses the integration's own retailer classes and scraper, so what works
here works the same way in Home Assistant.

Run it from the repository root, with the development environment active
(see "Setting up" in ``docs/development.md``):

    python scripts/check_price.py list
    python scripts/check_price.py check https://www.amazon.de/dp/B0ABCDEFGH
    python scripts/check_price.py check --retailer amazon --locale de --item B0ABCDEFGH
    python scripts/check_price.py parse saved_page.html --retailer amazon --locale de

Commands:

* ``list``: every registered retailer with its locales.
* ``check``: fetch product pages from the shop and show what was read.
  Several items on the same site share one session and are paced like the
  integration paces them, with a countdown showing each pause. ``--fast``
  skips the pauses, which makes a block
  more likely; ``--save-html`` keeps each page (in ``pages/`` unless a
  directory is given) so it can be parsed again
  offline.
* ``parse``: read a product page saved to a file. No network is used, so
  this is the quickest way to work on ``parse_product_page``. Give
  ``--item`` for pages that list several variants (sizes, editions), so the
  right one is picked, as ``check`` does.

Retailers read through the shop's API (eBay, Best Buy, Kroger, Etsy) need
keys. ``check`` reads them from environment variables named
``PRICE_CHECKER_<RETAILER>_<KEY>``, for example
``PRICE_CHECKER_EBAY_CLIENT_ID``; ``list`` shows the names for each
retailer. Their responses are saved as ``.json`` files and can be parsed
like pages.

The exit status is 0 when every item was read and 1 otherwise.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
import logging
import math
import os
from pathlib import Path
import sys
import time

# Make ``custom_components`` importable when run as ``python scripts/check_price.py``.
REPOSITORY_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY_ROOT))

#: Where ``--save-html`` saves pages when no directory is given. Ignored by
#: git (see ``.gitignore``).
DEFAULT_SAVE_HTML_DIRECTORY = REPOSITORY_ROOT / "pages"

try:
    from custom_components.price_checker.retailers import (
        ApiRetailer,
        LocaleCode,
        ProductInformation,
        ProductPageParseError,
        Retailer,
        find_retailer_for_url,
        get_all_retailers,
        get_retailer,
    )
    from custom_components.price_checker.scraper import Scraper, ScraperError
except ModuleNotFoundError as missing_module_error:
    sys.exit(
        f"error: {missing_module_error}.\n"
        "The tool needs the development environment. From the repository root, run once:\n"
        "    python3 -m venv .venv\n"
        "    source .venv/bin/activate\n"
        "    pip install -r requirements_development.txt\n"
        "and in each new terminal run 'source .venv/bin/activate' first.\n"
        "See docs/development.md for details."
    )


@dataclass
class Item:
    """One item to check, resolved to its retailer."""

    retailer: Retailer
    locale_code: LocaleCode
    item_identifier: str

    @property
    def url(self) -> str:
        """The product page address the integration would load."""
        return self.retailer.build_item_url(self.item_identifier, self.locale_code)

    @property
    def file_name(self) -> str:
        """A file name for the saved page, safe on every operating system."""
        safe_identifier = "".join(character if character.isalnum() else "_" for character in self.item_identifier)
        extension = "json" if self.retailer.requires_api_keys else "html"
        return f"{self.retailer.name}_{self.locale_code}_{safe_identifier}.{extension}"


class CommandLineError(Exception):
    """A problem with the arguments, shown to the user without a traceback."""


# ----------------------------------------------------------------------
# Commands
# ----------------------------------------------------------------------


def list_retailers() -> int:
    """Print every registered retailer and its locales."""
    for retailer in get_all_retailers():
        print(f"{retailer.display_name} (name: {retailer.name})")
        print(f"  Item identifier: {retailer.item_identifier_description}")
        if isinstance(retailer, ApiRetailer):
            names = ", ".join(api_key_variable_name(retailer, field.key) for field in retailer.api_key_fields)
            print(f"  Needs API keys:  {names}")
        for locale in retailer.locales.values():
            print(f"  {locale.code:<6} {locale.host_name:<28} {locale.currency}")
        print()
    return 0


def api_key_variable_name(retailer: Retailer, key: str) -> str:
    """The environment variable holding one of a retailer's API keys."""
    return f"PRICE_CHECKER_{retailer.name.upper()}_{key.upper()}"


def read_api_keys(items: list[Item]) -> dict[str, dict[str, str]]:
    """Read the API keys of every retailer in ``items`` that needs them."""
    api_keys: dict[str, dict[str, str]] = {}
    for item in items:
        retailer = item.retailer
        if not isinstance(retailer, ApiRetailer) or retailer.name in api_keys:
            continue
        names = {field.key: api_key_variable_name(retailer, field.key) for field in retailer.api_key_fields}
        missing = [name for name in names.values() if not os.environ.get(name)]
        if missing:
            raise CommandLineError(
                f"{retailer.display_name} is read through its API and needs keys. Set these environment "
                f"variables: {', '.join(missing)}. {retailer.api_key_instructions}"
            )
        api_keys[retailer.name] = {key: os.environ[name] for key, name in names.items()}
    return api_keys


async def async_check_items(
    items: list[Item],
    fast: bool,
    save_html_directory: Path | None,
    api_keys: dict[str, dict[str, str]] | None = None,
) -> int:
    """Fetch and parse each item, printing the result as it arrives.

    ``api_keys`` holds the keys of retailers read through an API, by retailer
    name (see ``read_api_keys``).
    """
    if save_html_directory is not None:
        await asyncio.to_thread(save_html_directory.mkdir, parents=True, exist_ok=True)

    scraper = Scraper(wait_between_pages=not fast, wait_function=async_wait_with_countdown)
    failures = 0
    try:
        for item in items:
            print_item_heading(item)
            try:
                product_page = await scraper.async_fetch_and_parse_product_page(
                    item.retailer, item.locale_code, item.url, api_keys=(api_keys or {}).get(item.retailer.name)
                )
            except ScraperError as error:
                # Keep whatever the site sent back (a bot check page, an error
                # page or an unreadable product page): those are the ones to debug.
                if error.html is not None:
                    save_page(save_html_directory, item, error.html)
                print_field("Error", f"{type(error).__name__}: {error}")
                failures += 1
            else:
                save_page(save_html_directory, item, product_page.html)
                print_product_information(product_page.information)
            print()
    finally:
        await scraper.async_close()
    return 1 if failures else 0


async def async_wait_with_countdown(seconds: float, reason: str) -> None:
    """Pause like the integration does, showing how long is left.

    The scraper calls this for every pause. In a terminal the countdown is
    updated once a second on one line, which is cleared when the pause ends.
    When the output is not a terminal (for example a log file) a single line
    is written instead. The countdown goes to standard error so the results
    on standard output stay clean.
    """
    stream = sys.stderr
    if not stream.isatty():
        print(f"  Waiting {describe_seconds(seconds)} {reason}...", file=stream, flush=True)
        await asyncio.sleep(seconds)
        return

    deadline = time.monotonic() + seconds
    try:
        while (remaining := deadline - time.monotonic()) > 0:
            stream.write(f"\r\x1b[2K  Waiting {describe_seconds(remaining)} {reason}... (--fast skips these pauses)")
            stream.flush()
            # Sleep to the next whole second so the count ticks evenly.
            await asyncio.sleep(min(remaining, remaining % 1 or 1.0))
    finally:
        stream.write("\r\x1b[2K")  # Clear the countdown line.
        stream.flush()


def describe_seconds(seconds: float) -> str:
    """Round up to whole seconds: ``"1 second"``, ``"42 seconds"``."""
    whole_seconds = max(1, math.ceil(seconds - 0.05))
    return f"{whole_seconds} second{'' if whole_seconds == 1 else 's'}"


def save_page(save_html_directory: Path | None, item: Item, html: str) -> None:
    """Save the page (or API response) when ``--save-html`` was given."""
    if save_html_directory is None:
        return
    saved_path = save_html_directory / item.file_name
    saved_path.write_text(html, encoding="utf-8")
    print_field("Saved page", str(saved_path))


def parse_file(path: Path, retailer: Retailer, locale_code: LocaleCode, item_identifier: str | None = None) -> int:
    """Parse a saved product page and print the result."""
    try:
        html = path.read_text(encoding="utf-8", errors="replace")
    except OSError as error:
        raise CommandLineError(f"Could not read {path}: {error}") from error
    print_field("File", str(path))
    print_field("Retailer", f"{retailer.display_name} ({locale_code})")
    succeeded = print_parse_result(retailer, locale_code, html, item_identifier)
    return 0 if succeeded else 1


# ----------------------------------------------------------------------
# Output
# ----------------------------------------------------------------------


def print_field(label: str, value: object) -> None:
    """Print one aligned ``label: value`` line."""
    print(f"  {label + ':':<18} {value}")


def print_item_heading(item: Item) -> None:
    """Print what is about to be checked, and whether the address round trips.

    ``build_item_url`` and ``parse_url`` must agree, or the integration's
    manual entry form will reject valid identifiers.
    """
    print(item.url)
    print_field("Retailer", f"{item.retailer.display_name} ({item.locale_code})")
    print_field("Item identifier", item.item_identifier)
    round_trip = item.retailer.parse_url(item.url)
    if round_trip == (item.locale_code, item.item_identifier):
        print_field("Address check", "ok")
    else:
        print_field(
            "Address check",
            f"PROBLEM: parsing the built address gives {round_trip}, "
            f"expected {(item.locale_code, item.item_identifier)}",
        )


def print_parse_result(
    retailer: Retailer, locale_code: LocaleCode, html: str, item_identifier: str | None = None
) -> bool:
    """Check and parse a saved page and print what was found.

    Used by the ``parse`` command. Fetched pages go through
    ``Scraper.async_fetch_and_parse_product_page`` instead, which does the
    same checks. Returns ``True`` on success.
    """
    if retailer.is_blocked_page(html):
        print_field("Error", "the page looks like a bot check page (matched blocked_page_markers)")
        return False
    try:
        information: ProductInformation = retailer.parse_product_page(html, locale_code, item_identifier)
    except ProductPageParseError as error:
        print_field("Error", f"ProductPageParseError: {error}")
        return False
    print_product_information(information)
    return True


def print_product_information(information: ProductInformation) -> None:
    """Print what was read from a product page."""
    print_field("Price", information.price if information.price is not None else "none found")
    print_field("Currency", information.currency)
    print_field("Available", information.available)
    print_field("Product name", information.product_name)
    print_field("Image", information.image_url)
    print_field("Seller", information.seller)
    print_field("Condition", information.condition)
    print_field("Delivery cost", information.delivery_cost)


# ----------------------------------------------------------------------
# Arguments
# ----------------------------------------------------------------------


def build_argument_parser() -> argparse.ArgumentParser:
    """Describe the commands and their arguments."""
    parser = argparse.ArgumentParser(
        prog="check_price.py",
        description="Try out Price Checker retailers without Home Assistant running.",
    )
    parser.add_argument("--verbose", action="store_true", help="show every request the scraper makes")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("list", help="list retailers and their locales")

    check = commands.add_parser(
        "check",
        help="fetch product pages from the shop",
        description="Give product addresses, or --retailer, --locale and one or more --item.",
    )
    check.add_argument("urls", nargs="*", metavar="URL", help="product page address")
    check.add_argument("--retailer", help="retailer name, see the list command")
    check.add_argument("--locale", help="locale code, for example de")
    check.add_argument(
        "--item", action="append", default=[], dest="items", metavar="IDENTIFIER", help="item identifier; repeatable"
    )
    check.add_argument("--fast", action="store_true", help="skip the pauses between pages (more likely to be blocked)")
    check.add_argument(
        "--save-html",
        nargs="?",
        const=str(DEFAULT_SAVE_HTML_DIRECTORY),
        metavar="DIRECTORY",
        help="save every fetched page, in DIRECTORY or by default the repository's pages/ folder",
    )

    parse = commands.add_parser("parse", help="read a product page saved to a file, without the network")
    parse.add_argument("file", type=Path, help="saved HTML file (or JSON file for API retailers)")
    parse.add_argument("--retailer", required=True, help="retailer name, see the list command")
    parse.add_argument("--locale", required=True, help="locale code, for example de")
    parse.add_argument("--item", metavar="IDENTIFIER", help="item identifier, to pick the right variant")

    return parser


def resolve_retailer(name: str, locale_text: str) -> tuple[Retailer, LocaleCode]:
    """Return the named retailer and its locale after checking both exist."""
    try:
        retailer = get_retailer(name)
    except KeyError:
        names = ", ".join(retailer.name for retailer in get_all_retailers())
        raise CommandLineError(f"Unknown retailer {name!r}. Known retailers: {names}") from None
    if locale_text not in retailer.locales:
        raise CommandLineError(
            f"{retailer.display_name} has no locale {locale_text!r}. Locales: {', '.join(retailer.locales)}"
        )
    return retailer, LocaleCode(locale_text)


def resolve_save_html_directory(arguments: argparse.Namespace) -> Path | None:
    """Return where to save pages, or ``None`` when ``--save-html`` was not given.

    In ``check --save-html https://...`` the address would be taken as the
    directory, so an address there is moved back to the list of addresses
    and the default directory is used.
    """
    if arguments.save_html is None:
        return None
    if "://" in arguments.save_html:
        arguments.urls.insert(0, arguments.save_html)
        return DEFAULT_SAVE_HTML_DIRECTORY
    return Path(arguments.save_html)


def resolve_items(arguments: argparse.Namespace) -> list[Item]:
    """Turn the ``check`` arguments into a list of items."""
    items: list[Item] = []
    for url in arguments.urls:
        match = find_retailer_for_url(url)
        if match is None:
            raise CommandLineError(f"No retailer recognises this as a product page: {url}")
        items.append(Item(*match))

    if arguments.items:
        if not (arguments.retailer and arguments.locale):
            raise CommandLineError("--item needs --retailer and --locale")
        retailer, locale_code = resolve_retailer(arguments.retailer, arguments.locale)
        for item_identifier in arguments.items:
            # Normalise the identifier the same way the integration's form does.
            parsed = retailer.parse_url(retailer.build_item_url(item_identifier.strip(), locale_code))
            if parsed is None:
                raise CommandLineError(
                    f"{item_identifier!r} is not a valid {retailer.display_name} item identifier. "
                    f"{retailer.item_identifier_description}"
                )
            items.append(Item(retailer, locale_code, parsed[1]))

    if not items:
        raise CommandLineError("Give at least one product address, or --retailer, --locale and --item")
    return items


def main(argument_list: list[str] | None = None) -> int:
    """Run the tool and return the exit status."""
    arguments = build_argument_parser().parse_args(argument_list)
    logging.basicConfig(
        level=logging.DEBUG if arguments.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )
    try:
        if arguments.command == "list":
            return list_retailers()
        if arguments.command == "parse":
            retailer, locale_code = resolve_retailer(arguments.retailer, arguments.locale)
            return parse_file(arguments.file, retailer, locale_code, arguments.item)
        save_html_directory = resolve_save_html_directory(arguments)
        items = resolve_items(arguments)
        return asyncio.run(async_check_items(items, arguments.fast, save_html_directory, read_api_keys(items)))
    except CommandLineError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
