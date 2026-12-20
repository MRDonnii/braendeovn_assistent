"""Shared pytest fixtures for Brændeovns- & Varmefordelings-Assistent."""

import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in Home Assistant test harness."""
    yield
