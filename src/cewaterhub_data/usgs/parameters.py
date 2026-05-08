"""USGS NWIS parameter codes and site-ID helpers.

The full parameter dictionary lives at:
https://help.waterdata.usgs.gov/codes-and-parameters/parameters

This module ships the subset most commonly used in surface-water and
water-quality work. Callers can pass any 5-digit code; this dict is only a
display lookup.
"""

from __future__ import annotations

PARAMETER_NAMES: dict[str, str] = {
    "00060": "Streamflow (cfs)",
    "00065": "Gage Height (ft)",
    "00010": "Water Temperature (degC)",
    "00020": "Air Temperature (degC)",
    "00021": "Air Temperature (degF)",
    "00045": "Precipitation (in)",
    "00095": "Conductivity (uS/cm)",
    "00300": "Dissolved Oxygen (mg/L)",
    "00400": "pH",
    "00410": "Alkalinity (mg/L)",
    "00440": "Bicarbonate (mg/L)",
    "00530": "Total Suspended Solids (mg/L)",
    "00600": "Total Nitrogen (mg/L)",
    "00610": "Ammonia (mg/L)",
    "00620": "Nitrate (mg/L)",
    "00625": "Total Kjeldahl Nitrogen (mg/L)",
    "00630": "Nitrate + Nitrite (mg/L)",
    "00665": "Total Phosphorus (mg/L)",
    "00680": "Total Organic Carbon (mg/L)",
    "00915": "Calcium (mg/L)",
    "00925": "Magnesium (mg/L)",
    "00930": "Sodium (mg/L)",
    "00935": "Potassium (mg/L)",
    "00940": "Chloride (mg/L)",
    "00945": "Sulfate (mg/L)",
    "00950": "Fluoride (mg/L)",
    "01046": "Iron (ug/L)",
    "01056": "Manganese (ug/L)",
    "32209": "Chlorophyll-a (ug/L)",
    "63680": "Turbidity (NTU)",
    "70301": "Dissolved Solids (mg/L)",
    "72019": "Depth to Water (ft)",
    "72020": "Elevation of Water Surface (ft)",
    "80154": "Suspended Sediment (mg/L)",
    "80155": "Suspended Sediment Load (tons/day)",
    "99133": "Nitrate + Nitrite (mg/L as N)",
}


def normalize_site_id(site_id: str | int) -> str:
    """Pad a numeric USGS site ID to at least 8 digits.

    USGS site IDs are stored as zero-padded strings (e.g. ``07194800``).
    Many users type the integer form (``7194800``) which the API rejects.
    Non-numeric IDs (some agency partner sites use letters) pass through
    unchanged.
    """
    s = str(site_id).strip()
    if s.isdigit() and len(s) < 8:
        return s.zfill(8)
    return s
