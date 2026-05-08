"""NOAA dataset and data-type constants.

Source: https://www.ncdc.noaa.gov/cdo-web/webservices/v2
"""

from __future__ import annotations

CDO_DATASETS: dict[str, str] = {
    "GHCND": "Global Historical Climatology Network - Daily",
    "GSOM": "Global Summary of the Month",
    "GSOY": "Global Summary of the Year",
    "NORMAL_DLY": "Daily Climate Normals",
    "NORMAL_MLY": "Monthly Climate Normals",
    "PRECIP_15": "Precipitation 15 Minute",
    "PRECIP_HLY": "Precipitation Hourly",
}

ACCESS_DATASETS: dict[str, str] = {
    "daily-summaries": "Daily Summaries",
    "global-marine": "Global Marine Data",
    "global-summary-of-the-year": "Global Summary of the Year",
    "global-hourly": "Global Hourly",
    "normals-daily": "Daily Climate Normals",
    "normals-monthly": "Monthly Climate Normals",
}

DATA_TYPES: dict[str, dict[str, str]] = {
    "TMAX": {"name": "Maximum Temperature", "units": "degC"},
    "TMIN": {"name": "Minimum Temperature", "units": "degC"},
    "TAVG": {"name": "Average Temperature", "units": "degC"},
    "TOBS": {"name": "Temperature at Observation Time", "units": "degC"},
    "PRCP": {"name": "Precipitation", "units": "mm"},
    "SNOW": {"name": "Snowfall", "units": "mm"},
    "SNWD": {"name": "Snow Depth", "units": "mm"},
    "AWND": {"name": "Average Wind Speed", "units": "m/s"},
    "WSF2": {"name": "Fastest 2-minute Wind Speed", "units": "m/s"},
    "WSF5": {"name": "Fastest 5-second Wind Speed", "units": "m/s"},
}

CDO_BASE = "https://www.ncei.noaa.gov/cdo-web/api/v2"
ACCESS_BASE = "https://www.ncei.noaa.gov/access/services/data/v1"
