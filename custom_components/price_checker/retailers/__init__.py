"""Retailer registry.

Retailers live in one folder per country (``united_kingdom``, ``germany``,
...), and those serving several countries in ``international``. Every module
in those folders is imported when this package is first imported, and every
concrete subclass of ``Retailer`` found in them is registered under its
``name``. Adding a retailer therefore only needs a new file in the right
folder; nothing else has to be edited. A new country needs a new folder with
an ``__init__.py``. The base class modules (``base.py`` and ``api_base.py``)
are skipped.

Home Assistant imports custom integrations in a worker thread, so the module
imports done here do not block the event loop.
"""

from __future__ import annotations

import importlib
import inspect
import logging
import pkgutil

from .api_base import (
    ApiError,
    ApiItemNotFoundError,
    ApiKeyField,
    ApiKeys,
    ApiKeysRejectedError,
    ApiRetailer,
)
from .base import (
    Currency,
    ItemCondition,
    LocaleCode,
    ProductInformation,
    ProductPageParseError,
    Retailer,
    RetailerLocale,
)

_LOGGER = logging.getLogger(__name__)

__all__ = [
    "ApiError",
    "ApiItemNotFoundError",
    "ApiKeyField",
    "ApiKeys",
    "ApiKeysRejectedError",
    "ApiRetailer",
    "Currency",
    "ItemCondition",
    "LocaleCode",
    "ProductInformation",
    "ProductPageParseError",
    "Retailer",
    "RetailerLocale",
    "find_retailer_for_url",
    "get_all_retailers",
    "get_retailer",
]

_RETAILERS: dict[str, Retailer] = {}


def _discover_retailers() -> None:
    """Import every module in this package and register its retailers."""
    for module_information in pkgutil.walk_packages(__path__, prefix=f"{__name__}."):
        short_name = module_information.name.rsplit(".", 1)[-1]
        if module_information.ispkg or short_name in ("base", "api_base") or short_name.startswith("_"):
            continue
        try:
            module = importlib.import_module(module_information.name)
        except Exception:  # A broken retailer must not break the others.
            _LOGGER.exception("Could not load retailer module %s", module_information.name)
            continue
        for _, candidate in inspect.getmembers(module, inspect.isclass):
            if (
                issubclass(candidate, Retailer)
                and candidate is not Retailer
                and not inspect.isabstract(candidate)
                and candidate.__module__ == module.__name__
            ):
                retailer = candidate()
                if retailer.name in _RETAILERS:
                    _LOGGER.error("Two retailers use the name %s; ignoring %s", retailer.name, candidate)
                    continue
                _RETAILERS[retailer.name] = retailer


def get_retailer(name: str) -> Retailer:
    """Return the registered retailer with the given name or raise ``KeyError``."""
    return _RETAILERS[name]


def get_all_retailers() -> list[Retailer]:
    """Return every registered retailer, sorted by display name."""
    return sorted(_RETAILERS.values(), key=lambda retailer: retailer.display_name.lower())


def find_retailer_for_url(url: str) -> tuple[Retailer, LocaleCode, str] | None:
    """Find which retailer a product address belongs to.

    Returns ``(retailer, locale_code, item_identifier)`` or ``None`` when no
    retailer recognises the address.
    """
    for retailer in _RETAILERS.values():
        parsed = retailer.parse_url(url)
        if parsed is not None:
            locale_code, item_identifier = parsed
            return retailer, locale_code, item_identifier
    return None


_discover_retailers()
