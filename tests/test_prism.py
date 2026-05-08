"""Smoke tests for the PRISM module.

These tests don't require xarray/rasterio — they only exercise validation
and date normalization.
"""

from __future__ import annotations

import pytest

from cewaterhub_data.prism import validate_date_range
from cewaterhub_data.prism.client import _normalize_date
from cewaterhub_data.prism.errors import PRISMValidationError


def test_validate_date_range_daily() -> None:
    start, end = validate_date_range("2024-01-01", "2024-01-31", "daily")
    assert start.year == 2024
    assert end.month == 1


def test_validate_date_range_monthly() -> None:
    validate_date_range("2024-01", "2024-12", "monthly")


def test_validate_date_range_annual() -> None:
    validate_date_range("2020", "2024", "annual")


def test_validate_date_range_rejects_inverted() -> None:
    with pytest.raises(PRISMValidationError):
        validate_date_range("2024-12-31", "2024-01-01", "daily")


def test_validate_date_range_rejects_bad_format() -> None:
    with pytest.raises(PRISMValidationError):
        validate_date_range("2024/01/01", "2024/01/31", "daily")


def test_validate_date_range_rejects_unknown_temporal() -> None:
    with pytest.raises(PRISMValidationError):
        validate_date_range("2024-01-01", "2024-01-31", "weekly")


def test_normalize_date_strips_hyphens() -> None:
    assert _normalize_date("2024-01-15", "daily") == "20240115"
    assert _normalize_date("2024-01", "monthly") == "202401"
    assert _normalize_date("2024", "annual") == "2024"


def test_normalize_date_rejects_wrong_length() -> None:
    with pytest.raises(PRISMValidationError):
        _normalize_date("2024", "daily")
