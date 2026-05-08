"""PRISM Climate Group client.

Public API:

    from cewaterhub_data.prism import (
        PRISMClient,
        PRISMError,
        validate_date_range,
        REGIONS,
        RESOLUTIONS,
        VARIABLES,
    )

PRISM serves gridded climate data; this module returns
``xarray.Dataset`` objects (the standard container for gridded climate
data). The optional dependencies ``xarray``, ``rasterio``, ``shapely``,
and ``numpy`` must be installed:

    pip install cewaterhub-data[prism]

Citation: PRISM Climate Group, Oregon State University,
https://prism.oregonstate.edu. Please cite when publishing.
"""

from __future__ import annotations

from .client import PRISMClient
from .constants import REGIONS, RESOLUTIONS, VARIABLES
from .errors import PRISMError
from .geometry import load_geometry
from .validate import validate_date_range

__all__ = [
    "PRISMClient",
    "PRISMError",
    "REGIONS",
    "RESOLUTIONS",
    "VARIABLES",
    "load_geometry",
    "validate_date_range",
]
