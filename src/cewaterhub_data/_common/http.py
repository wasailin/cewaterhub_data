"""Shared HTTP client with retry/backoff and optional on-disk caching.

Every agency client builds on top of ``build_client`` so they get the same
retry policy, the same caching behaviour, and the same User-Agent.
"""

from __future__ import annotations

import os
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from typing import Any

import httpx
from tenacity import (
    RetryError,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from .errors import AuthError, HTTPError, RateLimitError
from .logging import get_logger

logger = get_logger(__name__)

DEFAULT_TIMEOUT = httpx.Timeout(60.0, connect=10.0)

try:
    _VERSION = _pkg_version("cewaterhub-data")
except PackageNotFoundError:
    _VERSION = "0+unknown"

DEFAULT_USER_AGENT = (
    f"cewaterhub-data/{_VERSION} "
    "(+https://github.com/wasailin/cewaterhub_data_access_modules)"
)

_RETRYABLE_STATUS = {429, 500, 502, 503, 504}


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in _RETRYABLE_STATUS
    return isinstance(exc, (httpx.TransportError, httpx.TimeoutException))


def build_client(
    *,
    base_url: str | None = None,
    headers: dict[str, str] | None = None,
    timeout: httpx.Timeout | float | None = None,
    cache_dir: str | None = None,
) -> httpx.Client:
    """Construct an ``httpx.Client`` with the package's standard config.

    Args:
        base_url: Optional base URL the client will join request paths to.
        headers: Default headers (will be merged with the standard
            ``User-Agent``).
        timeout: Per-request timeout. Defaults to 60s read / 10s connect.
        cache_dir: If set (or if ``CEWATERHUB_CACHE_DIR`` is set), enable
            an on-disk HTTP cache via ``hishel`` — only when ``hishel`` is
            installed (``pip install cewaterhub-data[cache]``).

    Returns:
        A configured ``httpx.Client``. Callers are responsible for closing
        it (use as a context manager, or call ``.close()``).
    """
    merged_headers = {"User-Agent": DEFAULT_USER_AGENT}
    if headers:
        merged_headers.update(headers)

    final_cache_dir = cache_dir or os.environ.get("CEWATERHUB_CACHE_DIR")
    transport: httpx.BaseTransport | None = None
    if final_cache_dir:
        try:
            import hishel  # type: ignore[import-not-found]

            storage = hishel.FileStorage(base_path=final_cache_dir)
            transport = hishel.CacheTransport(
                transport=httpx.HTTPTransport(),
                storage=storage,
            )
        except ImportError:
            logger.warning(
                "CEWATERHUB_CACHE_DIR is set but hishel is not installed; "
                "install with: pip install cewaterhub-data[cache]"
            )

    return httpx.Client(
        base_url=base_url or "",
        headers=merged_headers,
        timeout=timeout if timeout is not None else DEFAULT_TIMEOUT,
        transport=transport,
        follow_redirects=True,
    )


def _do_request(client: httpx.Client, method: str, url: str, **kwargs: Any) -> httpx.Response:
    response = client.request(method, url, **kwargs)
    if response.status_code in _RETRYABLE_STATUS:
        # Force tenacity to retry by raising; it will inspect the response.
        response.raise_for_status()
    return response


def request(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    max_attempts: int = 4,
    on_error_message: str | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """Send an HTTP request with retry on transient failures.

    Retries:
      * connection errors and timeouts
      * HTTP 429, 500, 502, 503, 504

    Maps non-retryable error responses to typed exceptions:
      * 401 / 403 → :class:`AuthError`
      * 429 (after retries exhausted) → :class:`RateLimitError`
      * other 4xx / 5xx → :class:`HTTPError`
    """
    runner = retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(max_attempts),
        wait=wait_exponential(multiplier=1, min=1, max=30),
        reraise=True,
    )(_do_request)

    try:
        response = runner(client, method, url, **kwargs)
    except RetryError as exc:  # pragma: no cover - tenacity's reraise=True bypasses this
        raise HTTPError(str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        response = exc.response

    if response.status_code >= 400:
        msg = on_error_message or f"{method} {url} -> HTTP {response.status_code}"
        if response.status_code in (401, 403):
            raise AuthError(msg, response=response)
        if response.status_code == 429:
            raise RateLimitError(msg, response=response)
        raise HTTPError(msg, response=response)
    return response
