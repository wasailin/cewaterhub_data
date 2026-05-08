"""Smoke tests for the shared common subpackage."""

from __future__ import annotations

import pytest

from cewaterhub_data._common.auth import REDACTED, load_token
from cewaterhub_data._common.errors import ConfigError


def test_load_token_explicit_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOO_TOKEN", "from-env")
    assert load_token("FOO_TOKEN", explicit="from-arg") == "from-arg"


def test_load_token_falls_back_to_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOO_TOKEN", "from-env")
    assert load_token("FOO_TOKEN") == "from-env"


def test_load_token_required_missing_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOO_TOKEN", raising=False)
    with pytest.raises(ConfigError):
        load_token("FOO_TOKEN")


def test_load_token_optional_missing_returns_none(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOO_TOKEN", raising=False)
    assert load_token("FOO_TOKEN", required=False) is None


def test_redacted_repr_does_not_leak() -> None:
    assert "redacted" in repr(REDACTED).lower()
