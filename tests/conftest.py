"""Shared pytest configuration.

Importing the ``cewaterhub_data`` package auto-loads the nearest
``.env`` so live integration tests pick up ``NOAA_API_KEY`` and friends.
This module simply ensures the package is imported early.
"""

from __future__ import annotations

import cewaterhub_data  # noqa: F401  -- side effect: load .env
