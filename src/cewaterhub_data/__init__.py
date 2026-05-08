"""cewaterhub-data: clean Python clients for USGS, PRISM, WQP, and NOAA.

Each agency lives in its own submodule:

    from cewaterhub_data.usgs import NWISClient
    from cewaterhub_data.prism import PRISMClient
    from cewaterhub_data.wqp import WQPClient
    from cewaterhub_data.noaa import CDOClient

Submodules are imported lazily — importing this package does not import
heavy optional dependencies (xarray, rasterio) until you actually use the
PRISM module.
"""

from __future__ import annotations

__version__ = "0.1.0"

__all__ = ["__version__"]
