# Architecture

## Files

```
custom_components/price_checker/
├── __init__.py          Integration setup, the refresh_item action
├── config_flow.py       Adding items, saving API keys, the options forms
├── api_keys.py          Finding a retailer's saved API keys
├── coordinator.py       Per item scheduling, minimum price, saved state
├── scraper.py           Shared fetcher: page sessions, pacing, blocks,
│                        and the API path for API retailers
├── browser_profiles.py  Browser identities (headers) used by sessions
├── entity.py            Base entity: links entities to the item's device
├── sensor.py            The price sensor
├── number.py            The target price
├── binary_sensor.py     The "Below target" sensor
├── button.py            The "Refresh price" button
├── const.py             Every constant and tunable delay
├── retailers/
│   ├── __init__.py      Finds and registers every retailer automatically
│   ├── base.py          Retailer and StructuredDataRetailer base classes,
│   │                    shared parsing helpers
│   ├── api_base.py      ApiRetailer and ClientCredentialsApiRetailer, for
│   │                    shops read through an API with the user's keys
│   ├── international/   Shops serving several countries
│   │   ├── amazon.py    Reads the visible page (no structured data)
│   │   ├── ikea.py      Structured data; locale is in the path
│   │   ├── ebay.py      Browse API (needs keys)
│   │   └── etsy.py      Open API v3 (needs keys)
│   ├── united_kingdom/  One file per shop, mostly a few lines each;
│   │                    costco.py and asos.py have extra reading code
│   ├── united_states/   Includes best_buy.py and kroger.py (APIs, need keys)
│   ├── germany/, france/, netherlands/, spain/, italy/, norway/, poland/
│   └── (each folder has an __init__.py so it is found)
├── manifest.json, services.yaml, strings.json, icons.json, translations/
├── brand/               The integration's icon, made from docs/icon.png
scripts/
├── check_price.py       Command line tool for trying retailers
├── survey_retailers.py  Checks which shops block plain requests
└── check_formatting.sh, lint.sh, type_check.sh  Checks run by CI and agents
```

## The main objects

**Item.** Each watched item is one Home Assistant config entry. Its `data`
holds the retailer name, locale code and item identifier, which never
change. Its `options` hold the update interval and random variation, which
the user can change.

**API keys entry.** A retailer that needs API keys has its keys saved once,
in a config entry of their own (title "eBay API keys" and so on). Its `data`
is `{"entry_type": "api_keys", "retailer": ..., "api_keys": {...}}` and its
unique identifier `api_keys_<retailer>`. It has no entities; setting it up
does nothing. `api_keys.py` finds it; items read it at every check, so
changed keys apply at once.

**Retailer** (`retailers/base.py`). Knows a shop's locales and how to go
between an item identifier and a product page address, and how to read
price, currency, availability, name, picture and offer details (seller,
condition, delivery cost) from a page. One instance per
retailer is created when the package is imported. Retailers have no Home
Assistant code in them, so they can be tested on their own. Most extend
`StructuredDataRetailer`, which reads the schema.org or Open Graph product
data shops embed for search engines, so they only describe their addresses.

**ApiRetailer** (`retailers/api_base.py`). A retailer read through the
shop's API instead of its pages (eBay, Etsy, Best Buy, Kroger). It still
recognises product page addresses, so items are added the same way. It also
lists the keys the user must enter (`api_key_fields`), checks them
(`async_validate_api_keys`) and fetches one item's data
(`async_fetch_product_data`), returning the JSON body that its
`parse_product_page` reads. `ClientCredentialsApiRetailer` adds the OAuth
token handling eBay and Kroger use: tokens are kept until shortly before
they expire and renewed once if refused.

**Scraper** (`scraper.py`). One for the whole integration, created in
`async_setup`. It keeps one `SiteState` per (retailer, locale), for example
Amazon `de`. All items on that site share the site's `BrowsingSession`
(cookies, browser identity, previous page), and a lock makes them take turns.

**PriceCheckerCoordinator** (`coordinator.py`). One per item. A Home
Assistant `DataUpdateCoordinator` that decides when the item is checked,
runs the check and holds the result as an `ItemData`.

**Entities** (`sensor.py`, `number.py`, `binary_sensor.py`, `button.py`). The
price sensor shows `ItemData`; the number sets its target price through
`async_set_target_price`; the binary sensor compares the two; the button
calls the coordinator's `async_force_refresh`.

## Life of an item

### Adding

1. `config_flow.py` either matches a pasted address with
   `find_retailer_for_url`, or builds an address from the chosen retailer,
   locale and identifier and parses it back to check the identifier.
2. The unique identifier `<retailer>_<locale>_<item identifier>` stops the
   same item being added twice.
3. If the retailer needs API keys and none are saved, the user is asked for
   them. They are checked with the shop's API, then saved as an API keys
   entry through a second flow (`async_step_import`), because one flow can
   create only one entry.
4. A config entry is created with default options.

Keys can also be saved or replaced from the menu's "Save or change a
retailer's API keys", and changed later with the keys entry's **Configure**
(`ApiKeysOptionsFlow`), where an empty secret keeps the saved one.

### Starting

`async_setup_entry` creates the coordinator and calls `async_load`, which:

1. Loads the item's saved `ItemData` from `.storage/price_checker.<entry id>`.
2. Chooses when the first check happens:
   - a new item: 5 to 30 seconds;
   - a saved planned check still in the future: keep it (but never later than
     one new interval, in case the interval was shortened);
   - otherwise: a random 1 to 15 minutes, so a restart does not check every
     item at once.
3. Sets that delay as the coordinator's `update_interval`.

No check happens during setup, so a slow or blocked shop never delays Home
Assistant starting.

### A check

`PriceCheckerCoordinator._async_update_data` runs when the timer fires or a
refresh is forced:

1. Picks the next interval: the user's interval times a random factor between
   `1 - variation` and `1 + variation`. Setting it as `update_interval` makes
   Home Assistant schedule the following check that far after this one.
2. Calls `Scraper.async_fetch_and_parse_product_page`, which fetches,
   checks and parses the page in one go:
   1. waits for the site's lock (other items on the same site may be ahead);
   2. refuses at once if the site is cooling down after a block;
   3. replaces the session if it has made too many requests or sat idle too
      long;
   4. for a fresh session, loads the home page first and pauses;
      otherwise waits until a random 20 to 75 seconds have passed since the
      previous page on that site;
   5. loads the product page with the session's headers, cookies and a
      `Referer` of the previous page;
   6. treats status 403, 429 or 503, or a page containing one of the
      retailer's `blocked_page_markers`, as a block (see below), and 404 as a
      missing item;
   7. parses the HTML with the retailer's `parse_product_page` in a worker
      thread, passing the item identifier read back from the address (pages
      listing several variants need it to pick the right one), because parsing large pages would otherwise hold up Home
      Assistant. A page the retailer cannot read raises
      `UnreadableProductPageError`, which carries the page.

   It returns a `ProductPage` (the HTML and the `ProductInformation`). Every
   failure is a `ScraperError`. Steps 1 to 6 are `Scraper.async_fetch_page`,
   which can be called on its own to get just the HTML.

   For an `ApiRetailer`, steps 1 to 6 are replaced by one API request with
   the saved keys (read by the coordinator with `get_saved_api_keys`), on a
   plain session with no browser imitation, locks or pauses. Missing keys
   raise `MissingApiKeysError` and refused keys `ApiKeysRejectedScraperError`.
   The JSON body is then parsed as in step 7.
3. Merges the result with the previous `ItemData`: updates the minimum price
   and its date when the new price is lower; keeps the previous price when
   the page shows none.
4. Saves `ItemData` to disk and returns it; the sensor updates.

If fetching or parsing fails, the previous data is kept with `last_error`
set. Only unexpected programming errors make the entity unavailable.

### Forcing a refresh

The `price_checker.refresh_item` action and the button both start
`async_force_refresh` as a background task, so they return immediately. It
runs a normal check unless one is already running for that item. Forced
checks still go through the site lock and pacing.

### Changing options

Saving the options form reloads the item. `async_load` then reschedules using
the new interval.

### Removing

`async_remove_entry` deletes the item's saved data. Removing an API keys
entry deletes the keys; that retailer's items then fail until keys are saved
again.

### Stopping Home Assistant

The scraper closes every open session when Home Assistant stops.

## Blocks

When a site blocks a request, the scraper:

1. throws the session away (its cookies and browser identity are likely
   flagged);
2. stops all requests to that site for 30 minutes, doubling after each block
   in a row up to 24 hours, with ±20% randomness;
3. resets the count after the next successful request.

While a site is paused, checks of its items fail at once with a message in
`last_error` and no request is sent.
