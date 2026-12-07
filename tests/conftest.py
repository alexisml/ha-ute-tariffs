"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def hass_config_dir() -> str:
    """Point Home Assistant at this repository so it finds custom_components/."""
    return str(Path(__file__).parent.parent)
