"""Browser identities the scraper can present to a site.

Each profile is a complete, self consistent set of request headers copied
from a real browser. Mixing headers from different browsers (for example a
Firefox user agent with Chrome's ``Sec-CH-UA`` client hints) is an easy way
for a site to spot a bot, so a session always uses one whole profile.

Keep these up to date. A browser version that is many months old is itself
a signal that the visitor is not a real person. When updating, copy the
headers from your own browser's developer tools (Network tab, any page
request) and keep the version numbers in the user agent and the client
hints the same.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random


@dataclass(frozen=True)
class BrowserProfile:
    """A named set of headers sent with every request in a session.

    ``Accept-Language``, ``Referer`` and the ``Sec-Fetch-Site`` header depend
    on the site and the previous page, so the scraper adds them per request.
    """

    name: str
    user_agent: str
    accept: str
    extra_headers: dict[str, str] = field(default_factory=dict)


_CHROME_ACCEPT = (
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,"
    "image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7"
)
_CHROME_CLIENT_HINT_BRANDS = '"Google Chrome";v="143", "Chromium";v="143", "Not A(Brand";v="24"'

BROWSER_PROFILES: tuple[BrowserProfile, ...] = (
    BrowserProfile(
        name="chrome_windows",
        user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
        ),
        accept=_CHROME_ACCEPT,
        extra_headers={
            "Sec-CH-UA": _CHROME_CLIENT_HINT_BRANDS,
            "Sec-CH-UA-Mobile": "?0",
            "Sec-CH-UA-Platform": '"Windows"',
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-User": "?1",
            "Sec-Fetch-Dest": "document",
            "Priority": "u=0, i",
        },
    ),
    BrowserProfile(
        name="chrome_macos",
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
        ),
        accept=_CHROME_ACCEPT,
        extra_headers={
            "Sec-CH-UA": _CHROME_CLIENT_HINT_BRANDS,
            "Sec-CH-UA-Mobile": "?0",
            "Sec-CH-UA-Platform": '"macOS"',
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-User": "?1",
            "Sec-Fetch-Dest": "document",
            "Priority": "u=0, i",
        },
    ),
    BrowserProfile(
        name="firefox_windows",
        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:146.0) Gecko/20100101 Firefox/146.0",
        accept="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        extra_headers={
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-User": "?1",
            "Sec-Fetch-Dest": "document",
            "Priority": "u=0, i",
        },
    ),
    BrowserProfile(
        name="safari_macos",
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
            "(KHTML, like Gecko) Version/26.2 Safari/605.1.15"
        ),
        accept="text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        extra_headers={
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "document",
            "Priority": "u=0, i",
        },
    ),
)


def choose_browser_profile(random_generator: random.Random) -> BrowserProfile:
    """Pick a profile at random for a new session."""
    return random_generator.choice(BROWSER_PROFILES)
