"""Water Quality Portal (WQP) client.

Public API:

    from cewaterhub_data.wqp import (
        WQPClient,
        WQPError,
        ResultResponse,
        StationResponse,
        ActivityResponse,
    )

Citation: National Water Quality Monitoring Council, Water Quality
Portal, https://www.waterqualitydata.us. Please cite when publishing.
"""

from __future__ import annotations

from .client import WQPClient
from .errors import WQPError
from .models import ActivityResponse, ResultResponse, StationResponse

__all__ = [
    "ActivityResponse",
    "ResultResponse",
    "StationResponse",
    "WQPClient",
    "WQPError",
]
