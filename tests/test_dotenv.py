"""Tests for the in-package ``.env`` loader."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from cewaterhub_data import load_dotenv


def test_load_dotenv_explicit_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOO_X", raising=False)
    env = tmp_path / ".env"
    env.write_text('FOO_X=bar\n# comment\nQUOTED="hello world"\n', encoding="utf-8")

    loaded = load_dotenv(env)

    assert loaded == env
    assert os.environ["FOO_X"] == "bar"
    assert os.environ["QUOTED"] == "hello world"


def test_load_dotenv_does_not_override_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALREADY_SET", "real")
    env = tmp_path / ".env"
    env.write_text("ALREADY_SET=fromfile\n", encoding="utf-8")

    load_dotenv(env)

    assert os.environ["ALREADY_SET"] == "real"


def test_load_dotenv_override_replaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OVERRIDE_ME", "old")
    env = tmp_path / ".env"
    env.write_text("OVERRIDE_ME=new\n", encoding="utf-8")

    load_dotenv(env, override=True)

    assert os.environ["OVERRIDE_ME"] == "new"


def test_load_dotenv_walks_up_from_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("WALK_UP_KEY", raising=False)
    env = tmp_path / ".env"
    env.write_text("WALK_UP_KEY=found\n", encoding="utf-8")
    nested = tmp_path / "a" / "b" / "c"
    nested.mkdir(parents=True)
    monkeypatch.chdir(nested)

    loaded = load_dotenv()

    assert loaded == env
    assert os.environ["WALK_UP_KEY"] == "found"


def test_load_dotenv_returns_none_when_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    # Walk-up will eventually find one outside tmp_path on dev machines,
    # so call with an explicit non-existent path instead.
    assert load_dotenv(tmp_path / "does-not-exist.env") is None
