"""Tests for the command line tool in ``scripts/check_price.py``."""

from __future__ import annotations

import io
import json
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.price_checker.scraper import SiteBlockedError
from scripts.check_price import async_wait_with_countdown, describe_seconds, main

AMAZON_PAGE = (
    '<html><span id="productTitle">Example Kettle</span>'
    '<div id="corePrice_feature_div"><span class="a-price"><span class="a-offscreen">49,99 €</span></span></div>'
    '<input id="add-to-cart-button"></html>'
)


@pytest.fixture
def fetch_page():
    """Replace the network fetch with a mock."""
    with patch("custom_components.price_checker.scraper.Scraper.async_fetch_page", new_callable=AsyncMock) as mock:
        mock.return_value = AMAZON_PAGE
        yield mock


def test_list(capsys):
    """Every retailer and its locales are listed."""
    assert main(["list"]) == 0
    output = capsys.readouterr().out
    assert "Amazon (name: amazon)" in output
    assert "www.amazon.de" in output
    assert "IKEA (name: ikea)" in output
    assert "Tesco" not in output


def test_parse_saved_page(tmp_path, capsys):
    """A saved page is parsed without the network."""
    page = tmp_path / "page.html"
    page.write_text(AMAZON_PAGE, encoding="utf-8")
    assert main(["parse", str(page), "--retailer", "amazon", "--locale", "de"]) == 0
    output = capsys.readouterr().out
    assert "49.99" in output
    assert "Example Kettle" in output


def test_parse_with_item_picks_the_variant(tmp_path, capsys):
    """``--item`` picks the edition asked for on a page that lists several."""
    group = {
        "@type": "ProductGroup",
        "name": "The Bakery Dragon",
        "hasVariant": [
            {
                "@type": "Product",
                "name": "eBook",
                "url": "https://x/w/1?ean=9798217118762",
                "offers": {"price": "5.99"},
            },
            {
                "@type": "Product",
                "name": "Hardcover",
                "url": "https://x/w/1?ean=9798217118748",
                "offers": {"price": "19.99"},
            },
        ],
    }
    page = tmp_path / "page.html"
    page.write_text(f'<script type="application/ld+json">{json.dumps(group)}</script>', encoding="utf-8")
    arguments = ["parse", str(page), "--retailer", "barnes_and_noble", "--locale", "us", "--item", "9798217118748"]
    assert main(arguments) == 0
    output = capsys.readouterr().out
    assert "19.99" in output
    assert "Hardcover" in output


def test_parse_reports_bot_check_page(tmp_path, capsys):
    """A captcha page is reported as a block, with a failing exit status."""
    page = tmp_path / "page.html"
    page.write_text('<form action="/errors/validateCaptcha"></form>', encoding="utf-8")
    assert main(["parse", str(page), "--retailer", "amazon", "--locale", "uk"]) == 1
    assert "bot check" in capsys.readouterr().out


def test_check_url_and_save_page(fetch_page, tmp_path, capsys):
    """A pasted address is fetched, parsed and saved."""
    exit_status = main(["check", "https://www.amazon.de/Kettle/dp/B0ABCDEFGH?ref=x", "--save-html", str(tmp_path)])
    assert exit_status == 0
    fetch_page.assert_awaited_once()
    assert fetch_page.await_args.args[2] == "https://www.amazon.de/dp/B0ABCDEFGH"
    output = capsys.readouterr().out
    assert "Address check:     ok" in output
    assert "49.99" in output
    assert (tmp_path / "amazon_de_B0ABCDEFGH.html").read_text(encoding="utf-8") == AMAZON_PAGE


def test_check_several_items_by_identifier(fetch_page, capsys):
    """Several identifiers on one site are checked in turn."""
    exit_status = main(
        ["check", "--retailer", "amazon", "--locale", "uk", "--item", "b0abcdefgh", "--item", "B0ZZZZZZZZ", "--fast"]
    )
    assert exit_status == 0
    assert fetch_page.await_count == 2
    assert "https://www.amazon.co.uk/dp/B0ABCDEFGH" in capsys.readouterr().out


def test_check_reports_blocks(fetch_page, capsys):
    """A blocked request is shown and gives a failing exit status."""
    fetch_page.side_effect = SiteBlockedError("Amazon refused the request (status 503)")
    assert main(["check", "https://www.amazon.de/dp/B0ABCDEFGH"]) == 1
    assert "SiteBlockedError" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["check"], "at least one product address"),
        (["check", "https://www.example.com/thing"], "No retailer recognises"),
        (["check", "--item", "B0ABCDEFGH"], "--item needs --retailer and --locale"),
        (["check", "--retailer", "nope", "--locale", "uk", "--item", "x"], "Unknown retailer"),
        (["check", "--retailer", "john_lewis", "--locale", "de", "--item", "x"], "has no locale"),
        (["check", "--retailer", "amazon", "--locale", "uk", "--item", "short"], "not a valid Amazon"),
    ],
)
def test_usage_errors(arguments, message, capsys):
    """Mistakes in the arguments are explained without a traceback."""
    assert main(arguments) == 2
    assert message in capsys.readouterr().err


def test_check_saves_unreadable_page(fetch_page, tmp_path, capsys):
    """A page that cannot be read is still saved, so it can be debugged."""
    fetch_page.return_value = "<html><body>Not a product</body></html>"
    exit_status = main(["check", "https://www.amazon.de/dp/B0ABCDEFGH", "--save-html", str(tmp_path)])
    assert exit_status == 1
    assert "UnreadableProductPageError" in capsys.readouterr().out
    assert "Not a product" in (tmp_path / "amazon_de_B0ABCDEFGH.html").read_text(encoding="utf-8")


class FakeTerminal(io.StringIO):
    """Captures output while claiming to be a terminal."""

    def isatty(self) -> bool:
        return True


@pytest.mark.parametrize(
    ("seconds", "expected"), [(0.2, "1 second"), (1.0, "1 second"), (41.3, "42 seconds"), (42.0, "42 seconds")]
)
def test_describe_seconds(seconds, expected):
    """Pauses are rounded up to whole seconds with the right plural."""
    assert describe_seconds(seconds) == expected


async def test_countdown_in_terminal(monkeypatch):
    """In a terminal the count goes down each second, then the line is cleared."""
    terminal = FakeTerminal()
    monkeypatch.setattr("sys.stderr", terminal)
    with (
        patch("scripts.check_price.asyncio.sleep", new_callable=AsyncMock) as sleep,
        patch("scripts.check_price.time.monotonic") as monotonic,
    ):
        clock = [100.0]
        monotonic.side_effect = lambda: clock[0]

        async def advance(seconds):
            clock[0] += seconds

        sleep.side_effect = advance
        await async_wait_with_countdown(2.5, "before the next page")

    output = terminal.getvalue()
    assert "Waiting 3 seconds before the next page" in output
    assert "Waiting 2 seconds" in output
    assert "Waiting 1 second before" in output
    assert output.endswith("\r\x1b[2K")
    assert sum(call.args[0] for call in sleep.await_args_list) == pytest.approx(2.5)


async def test_countdown_outside_terminal(capsys):
    """Outside a terminal one line is written and the full pause is taken."""
    with patch("scripts.check_price.asyncio.sleep", new_callable=AsyncMock) as sleep:
        await async_wait_with_countdown(42.0, "before the next page")
    assert capsys.readouterr().err == "  Waiting 42 seconds before the next page...\n"
    sleep.assert_awaited_once_with(42.0)


@pytest.mark.parametrize(
    "arguments",
    [
        ["check", "https://www.amazon.de/dp/B0ABCDEFGH", "--save-html"],
        # The address straight after the option is not taken as the directory.
        ["check", "--save-html", "https://www.amazon.de/dp/B0ABCDEFGH"],
    ],
)
def test_save_html_defaults_to_pages_folder(arguments, fetch_page, tmp_path, monkeypatch):
    """``--save-html`` without a directory saves to the repository's pages folder."""
    pages = tmp_path / "pages"
    monkeypatch.setattr("scripts.check_price.DEFAULT_SAVE_HTML_DIRECTORY", pages)
    assert main(arguments) == 0
    fetch_page.assert_awaited_once()
    assert (pages / "amazon_de_B0ABCDEFGH.html").read_text(encoding="utf-8") == AMAZON_PAGE


def test_check_saves_bot_check_page(fetch_page, tmp_path, capsys):
    """The page a site sends with a block is saved, so it can be inspected."""
    fetch_page.side_effect = SiteBlockedError(
        "Amazon refused the request for https://www.amazon.co.uk/ (status 403)", "<html>Access denied</html>"
    )
    assert main(["check", "https://www.amazon.co.uk/dp/B0ABCDEFGH", "--save-html", str(tmp_path)]) == 1
    assert "https://www.amazon.co.uk/ (status 403)" in capsys.readouterr().out
    assert (tmp_path / "amazon_uk_B0ABCDEFGH.html").read_text(encoding="utf-8") == "<html>Access denied</html>"


ETSY_LISTING = json.dumps(
    {
        "listing_id": 1234567890,
        "title": "Handmade mug",
        "state": "active",
        "quantity": 2,
        "price": {"amount": 2550, "divisor": 100, "currency_code": "GBP"},
    }
)
ETSY_MODULE = "custom_components.price_checker.retailers.international.etsy.EtsyRetailer"


def test_list_shows_api_key_variables(capsys):
    """Retailers read through an API show which environment variables hold their keys."""
    assert main(["list"]) == 0
    output = capsys.readouterr().out
    assert "PRICE_CHECKER_EBAY_CLIENT_ID, PRICE_CHECKER_EBAY_CLIENT_SECRET" in output
    assert "PRICE_CHECKER_BEST_BUY_API_KEY" in output


def test_check_api_retailer_without_keys(monkeypatch, capsys):
    """Missing keys are named before anything is fetched."""
    monkeypatch.delenv("PRICE_CHECKER_ETSY_API_KEY", raising=False)
    monkeypatch.setenv("PRICE_CHECKER_ETSY_SHARED_SECRET", "shared")
    assert main(["check", "https://www.etsy.com/listing/1234567890/mug"]) == 2
    error = capsys.readouterr().err
    assert "PRICE_CHECKER_ETSY_API_KEY" in error
    assert "PRICE_CHECKER_ETSY_SHARED_SECRET" not in error


def test_check_api_retailer_with_keys(monkeypatch, tmp_path, capsys):
    """Keys are read from the environment and the response is saved as JSON."""
    monkeypatch.setenv("PRICE_CHECKER_ETSY_API_KEY", "keystring")
    monkeypatch.setenv("PRICE_CHECKER_ETSY_SHARED_SECRET", "shared")
    with patch(f"{ETSY_MODULE}.async_fetch_product_data", new_callable=AsyncMock) as fetch:
        fetch.return_value = ETSY_LISTING
        exit_status = main(["check", "https://www.etsy.com/listing/1234567890/mug", "--save-html", str(tmp_path)])
    assert exit_status == 0
    assert fetch.await_args is not None
    assert fetch.await_args.args[1] == {"api_key": "keystring", "shared_secret": "shared"}
    assert "25.5" in capsys.readouterr().out
    assert (tmp_path / "etsy_global_1234567890.json").read_text(encoding="utf-8") == ETSY_LISTING
