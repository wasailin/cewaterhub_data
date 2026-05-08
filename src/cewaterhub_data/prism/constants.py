"""PRISM dataset and region constants.

Sources:
* https://prism.oregonstate.edu/documents/PRISM_terms_of_use.pdf
* https://services.nacse.org/prism/data/
"""

from __future__ import annotations

REGIONS: dict[str, str] = {
    "us": "Continental United States",
    "ak": "Alaska",
    "hi": "Hawaii",
    "pr": "Puerto Rico",
}

RESOLUTIONS: tuple[str, ...] = ("4km", "800m")

VARIABLES: dict[str, str] = {
    "ppt": "Precipitation (mm)",
    "tmin": "Daily minimum temperature (degC)",
    "tmax": "Daily maximum temperature (degC)",
    "tmean": "Daily mean temperature (degC)",
    "tdmean": "Daily mean dew point temperature (degC)",
    "vpdmin": "Daily minimum vapor pressure deficit (hPa)",
    "vpdmax": "Daily maximum vapor pressure deficit (hPa)",
}

TEMPORAL_RESOLUTIONS: tuple[str, ...] = ("daily", "monthly", "annual")

#: Continental US bounding box used as a "no clip" sentinel.
CONUS_BBOX: tuple[float, float, float, float] = (-125.0208, 20.9625, -66.4792, 49.3833)
