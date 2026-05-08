"""USGS Water Services (NWIS) client.

Public API:

    from cewaterhub_data.usgs import (
        NWISClient,
        NWISError,
        TimeSeriesResponse,
        SiteResponse,
        normalize_site_id,
        PARAMETER_NAMES,
    )

Citation: U.S. Geological Survey, USGS Water Data for the Nation, NWIS,
https://waterdata.usgs.gov/nwis. Please cite when publishing.
"""

from __future__ import annotations

from .client import NWISClient
from .errors import NWISError
from .models import SiteResponse, TimeSeriesResponse
from .parameters import PARAMETER_NAMES, normalize_site_id

__all__ = [
    "NWISClient",
    "NWISError",
    "PARAMETER_NAMES",
    "SiteResponse",
    "TimeSeriesResponse",
    "normalize_site_id",
]
