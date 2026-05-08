"""NOAA / NCEI client.

This module wraps two NOAA APIs:

* :class:`CDOClient`    - the Climate Data Online v2 REST API, which
                          requires a free token from NCEI.
* :class:`AccessClient` - the NCEI Access Data Service (no token needed).

Public API:

    from cewaterhub_data.noaa import (
        CDOClient,
        AccessClient,
        NOAAError,
        NOAARateLimitError,
        DataResponse,
        StationResponse,
    )

Citation: NOAA National Centers for Environmental Information (NCEI),
https://www.ncei.noaa.gov. Please cite when publishing.
"""

from __future__ import annotations

from .access_client import AccessClient
from .cdo_client import CDOClient
from .errors import NOAAError, NOAARateLimitError
from .models import DataResponse, StationResponse

__all__ = [
    "AccessClient",
    "CDOClient",
    "DataResponse",
    "NOAAError",
    "NOAARateLimitError",
    "StationResponse",
]
