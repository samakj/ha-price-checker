"""Constants shared across the Price Checker integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "price_checker"

# Keys stored in each config entry's ``data`` (fixed when the item is added).
CONFIGURATION_RETAILER: Final = "retailer"
CONFIGURATION_LOCALE: Final = "locale"
CONFIGURATION_ITEM_IDENTIFIER: Final = "item_identifier"
CONFIGURATION_NAME: Final = "name"
CONFIGURATION_URL: Final = "url"

# A config entry is either one watched item or one retailer's saved API keys.
# API key entries have ``entry_type`` set to ``api_keys`` and keep the keys
# under ``api_keys``, alongside ``retailer``. Item entries have no
# ``entry_type``.
CONFIGURATION_ENTRY_TYPE: Final = "entry_type"
ENTRY_TYPE_API_KEYS: Final = "api_keys"
CONFIGURATION_API_KEYS: Final = "api_keys"

# Keys stored in each config entry's ``options`` (changeable later).
OPTION_UPDATE_INTERVAL_MINUTES: Final = "update_interval_minutes"
OPTION_UPDATE_INTERVAL_VARIATION_PERCENT: Final = "update_interval_variation_percent"

DEFAULT_UPDATE_INTERVAL_MINUTES: Final = 360
MINIMUM_UPDATE_INTERVAL_MINUTES: Final = 30
MAXIMUM_UPDATE_INTERVAL_MINUTES: Final = 7 * 24 * 60
DEFAULT_UPDATE_INTERVAL_VARIATION_PERCENT: Final = 25
MAXIMUM_UPDATE_INTERVAL_VARIATION_PERCENT: Final = 50

# After Home Assistant starts, an item whose planned check is already overdue
# is checked after a random delay in this range (seconds), so a restart does
# not fire every request at once.
STARTUP_DELAY_MINIMUM_SECONDS: Final = 60
STARTUP_DELAY_MAXIMUM_SECONDS: Final = 15 * 60

# A newly added item is first checked after a random delay in this range
# (seconds), so the user sees a price quickly.
NEW_ITEM_DELAY_MINIMUM_SECONDS: Final = 5
NEW_ITEM_DELAY_MAXIMUM_SECONDS: Final = 30

# Pause between two consecutive page loads on the same site (seconds). This is
# how long a person might spend looking at one page before opening the next.
NAVIGATION_DELAY_MINIMUM_SECONDS: Final = 20.0
NAVIGATION_DELAY_MAXIMUM_SECONDS: Final = 75.0

# Pause after loading the home page of a fresh session before loading the
# first product page (seconds).
WARM_UP_DELAY_MINIMUM_SECONDS: Final = 4.0
WARM_UP_DELAY_MAXIMUM_SECONDS: Final = 12.0

# A session is thrown away and replaced after a random number of requests in
# this range, as a real browsing session would eventually end.
SESSION_REQUEST_LIMIT_MINIMUM: Final = 25
SESSION_REQUEST_LIMIT_MAXIMUM: Final = 60

# Sessions that have been idle for longer than this (seconds) are replaced,
# because a browser left alone for this long would have been closed.
SESSION_IDLE_LIMIT_SECONDS: Final = 12 * 60 * 60

# When a site blocks us, all requests to it stop for this long (seconds),
# doubling for each block in a row up to the maximum.
BLOCKED_COOLDOWN_INITIAL_SECONDS: Final = 30 * 60
BLOCKED_COOLDOWN_MAXIMUM_SECONDS: Final = 24 * 60 * 60

REQUEST_TIMEOUT_SECONDS: Final = 30

STORAGE_VERSION: Final = 1

MAXIMUM_TARGET_PRICE: Final = 1_000_000

SERVICE_REFRESH_ITEM: Final = "refresh_item"

DATA_SCRAPER: Final = "scraper"

# State attribute names.
ATTRIBUTE_MINIMUM_PRICE: Final = "minimum_price"
ATTRIBUTE_MINIMUM_PRICE_DATE: Final = "minimum_price_date"
ATTRIBUTE_LAST_UPDATED: Final = "last_updated"
ATTRIBUTE_NEXT_UPDATE: Final = "next_update"
ATTRIBUTE_AVAILABLE: Final = "available"
ATTRIBUTE_RETAILER: Final = "retailer"
ATTRIBUTE_RETAILER_LOCALE: Final = "retailer_locale"
ATTRIBUTE_ITEM_IDENTIFIER: Final = "item_identifier"
ATTRIBUTE_PRODUCT_NAME: Final = "product_name"
ATTRIBUTE_SELLER: Final = "seller"
ATTRIBUTE_CONDITION: Final = "condition"
ATTRIBUTE_DELIVERY_COST: Final = "delivery_cost"
ATTRIBUTE_TARGET_PRICE: Final = "target_price"
ATTRIBUTE_URL: Final = "url"
ATTRIBUTE_LAST_ERROR: Final = "last_error"
