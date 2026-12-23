"""Shared test fixtures."""

from __future__ import annotations

import gc

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load integrations from ``custom_components``."""
    return


@pytest.fixture(scope="session", autouse=True)
def start_domain_name_resolver_thread():
    """Start the DNS library's background thread before any test runs.

    ``pycares`` (used by aiohttp to look up host names) starts one
    long lived thread the first time a resolver is closed. The Home Assistant
    test plugin fails any test that leaves a new thread behind, so the thread
    is started here, before the plugin starts counting.
    """
    try:
        import pycares  # noqa: PLC0415
    except ImportError:
        return
    channel = pycares.Channel()
    del channel
    gc.collect()
