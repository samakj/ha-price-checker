# Avoiding detection

Shops try to block automated visitors. This integration tries to look like
one person occasionally browsing a shop. Each technique is listed below with
where it lives in the code and the constant that tunes it. All tunable
values are in `custom_components/price_checker/const.py`.

None of this applies to the retailers read through an API (eBay, Etsy, Best
Buy, Kroger). Their requests use the user's own API keys, say plainly what
they are and are not paced or disguised; each API sets its own request
limits. The update interval and its variation still apply to them.

## Summary

| Technique                                | Where                                             | Tuned by                                                |
| ---------------------------------------- | ------------------------------------------------- | ------------------------------------------------------- |
| Random variation of the update interval  | `coordinator.py` `_choose_next_interval`          | Item options                                            |
| Staggered start after a restart          | `coordinator.py` `async_load`                     | `STARTUP_DELAY_*`, `NEW_ITEM_DELAY_*`                   |
| Saved schedule across restarts           | `coordinator.py` `async_load`                     |                                                         |
| One shared session per site              | `scraper.py` `SiteState`, `BrowsingSession`       |                                                         |
| One request at a time per site           | `scraper.py` `SiteState.lock`                     |                                                         |
| Random pause between pages               | `scraper.py` `_async_wait_before_navigating`      | `NAVIGATION_DELAY_*`                                    |
| Home page visit before the first product | `scraper.py` `_async_warm_up`                     | `WARM_UP_DELAY_*`                                       |
| Realistic, consistent browser headers    | `browser_profiles.py`                             | Edit the profiles                                       |
| Local language header                    | `retailers/*.py` `RetailerLocale.accept_language` | Per locale                                              |
| Referer chain                            | `scraper.py` `_build_headers`                     |                                                         |
| Session replacement after a while        | `scraper.py` `BrowsingSession.is_worn_out`        | `SESSION_REQUEST_LIMIT_*`, `SESSION_IDLE_LIMIT_SECONDS` |
| Back off when blocked                    | `scraper.py` `_async_handle_block`                | `BLOCKED_COOLDOWN_*`                                    |
| Minimum interval                         | `config_flow.py` options form                     | `MINIMUM_UPDATE_INTERVAL_MINUTES`                       |

## Timing

### Random variation of the update interval

Requests at exact, regular times are an obvious sign of a script. After
every check, the wait until the next one is chosen again at random:

```
wait = interval × random number between (1 − variation) and (1 + variation)
```

With the default 360 minutes and 25%, each wait is between 270 and 450
minutes. The variation is set per item in its options (0 to 50%).

### Staggered start after a restart

Restarting Home Assistant would otherwise check every item at the same
moment. Instead:

- an item whose planned check is still in the future keeps that plan (the
  plan is saved to disk after every check);
- an item whose check is overdue is checked after a random 1 to 15 minutes;
- a newly added item is checked after a random 5 to 30 seconds.

### One request at a time per site, with random pauses

All items on the same site (same retailer and locale) take turns through a
lock. Before loading the next page, the scraper waits until a random 20 to
75 seconds have passed since the previous page on that site, like a person
reading one page before opening the next. If more time than that has already
passed, there is no wait.

Different sites do not wait for each other.

Forced refreshes also wait their turn, so pressing refresh on ten Amazon
items does not send ten requests at once.

### Minimum interval

The options form does not allow intervals below 30 minutes.

## Sessions

### One shared session per site

Each site gets one `aiohttp` session with its own cookie jar. Cookies the
shop sets (consent, location, session tokens) are sent back on later
requests, as a browser would. A new visitor without cookies on every request
is a common bot signal.

### Home page first

A fresh session first loads the shop's home page, then pauses 4 to 12
seconds, then loads the product. This collects the cookies a browser would
have, and the product request carries the home page as its `Referer`.

### Session replacement

A session is closed and replaced with a new one (new cookies, new browser
identity) when:

- it has made a random 25 to 60 requests, because real visits end; or
- it has been idle for more than 12 hours, because a real browser would
  have been closed; or
- the site blocked it.

## Request headers

### Consistent browser identity

`browser_profiles.py` holds complete header sets copied from real browsers
(Chrome on Windows and macOS, Firefox on Windows, Safari on macOS). Each new
session picks one at random and uses it for every request. The user agent
and Chrome's `Sec-CH-UA` client hints always agree, because a mismatch is
easy to spot.

**Keep the profiles current.** A browser version months out of date is
itself suspicious. To update, open your browser's developer tools, load any
page, copy the request headers from the Network tab, and update the version
numbers in both the user agent and the client hints.

### Local language

Each locale sends the `Accept-Language` a browser in that country would, for
example `de-DE,de;q=0.9,en;q=0.8` for amazon.de.

### Navigation headers

Each request includes the `Sec-Fetch-*` headers a browser sends for a page
navigation. The first page of a session uses `Sec-Fetch-Site: none` and no
`Referer` (as if typed into the address bar); later pages send the previous
page as `Referer` and `Sec-Fetch-Site: same-origin`.

### Compression

`Accept-Encoding` includes Brotli (`br`) only if a Brotli decoder is
installed, so the scraper never asks for a format it cannot read.

## Handling blocks

A response is treated as a block when its status is 403, 429 or 503, or when
it contains one of the retailer's `blocked_page_markers` (for example
Amazon's captcha page) or one of the `COMMON_BLOCKED_PAGE_MARKERS` shared by
every retailer (Akamai's challenge and "Access Denied" pages, and AWS WAF's
challenge page, which Amazon serves with status 202). Then:

1. The session is thrown away.
2. Every request to that site stops for 30 minutes, doubling with each block
   in a row (1 hour, 2 hours, ...) up to 24 hours, with ±20% randomness.
3. Items on that site report the pause in `last_error` without sending
   anything.
4. After the next successful request the doubling starts again from 30
   minutes.

Continuing to send requests after a block is the fastest way to turn a
temporary block into a long one.

## What this does not do

Be aware of these limits; strongly protected shops can still detect the
integration:

- **TLS and HTTP/2 fingerprints.** The connection is made by Python's
  `aiohttp` over HTTP/1.1, whose TLS handshake differs from a browser's.
  Services such as Akamai and Cloudflare can tell the difference whatever
  the headers say.
- **JavaScript.** No JavaScript is run, so pages that need it to show the
  price, or bot checks that need it, will fail.
- **Header order.** `aiohttp` may not send headers in exactly the order a
  browser does.
- **IP address.** All requests come from your home connection. No proxies
  are used.
- **Images, styles and scripts.** Only the HTML is loaded, which a shop can
  notice.

If a shop keeps blocking, raise the item's interval and variation, or raise
`NAVIGATION_DELAY_*` and `BLOCKED_COOLDOWN_*`.
