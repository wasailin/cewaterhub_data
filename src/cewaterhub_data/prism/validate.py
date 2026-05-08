"""Date and parameter validation for PRISM requests.

PRISM exposes daily, monthly, and annual products. The date string format
varies by temporal resolution, and the agency rejects requests with
mismatched formats.
"""

from __future__ import annotations

from datetime import datetime

from .errors import PRISMValidationError


def validate_date_range(
    start: str,
    end: str,
    temporal: str = "daily",
) -> tuple[datetime, datetime]:
    """Validate a (start, end) date pair against a temporal resolution.

    Args:
        start: Start date — ``YYYY-MM-DD`` for daily, ``YYYY-MM`` for
            monthly, ``YYYY`` for annual.
        end: End date in the same format as ``start``.
        temporal: ``"daily"``, ``"monthly"``, or ``"annual"``.

    Returns:
        ``(start_dt, end_dt)`` parsed datetimes.

    Raises:
        PRISMValidationError: on bad format, unknown temporal, or end < start.
    """
    fmt = {
        "daily": "%Y-%m-%d",
        "monthly": "%Y-%m",
        "annual": "%Y",
    }.get(temporal)
    if fmt is None:
        raise PRISMValidationError(
            f"Unknown temporal resolution {temporal!r}; "
            "expected one of: daily, monthly, annual"
        )
    try:
        start_dt = datetime.strptime(start, fmt)
        end_dt = datetime.strptime(end, fmt)
    except ValueError as exc:
        raise PRISMValidationError(
            f"Bad {temporal} date — expected format {fmt!r}: {exc}"
        ) from exc
    if end_dt < start_dt:
        raise PRISMValidationError(f"end ({end}) is before start ({start})")
    return start_dt, end_dt
