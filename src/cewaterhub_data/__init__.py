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

import os as _os

from ._common.dotenv import load_dotenv

__version__ = "0.1.0"

# Auto-load the nearest ``.env`` so application code (not just tests) sees
# tokens like NOAA_API_KEY without manual wiring. Existing env vars are
# never overridden. Set ``CEWATERHUB_DISABLE_DOTENV=1`` to opt out.
if _os.environ.get("CEWATERHUB_DISABLE_DOTENV", "").lower() not in ("1", "true", "yes"):
    load_dotenv()

__all__ = ["__version__", "load_dotenv"]
