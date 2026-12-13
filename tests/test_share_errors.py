"""Regression tests for rejected share requests and safe rendering."""

from dataclasses import replace
from unittest.mock import patch

import pytest
from aiohttp import web
from aiohttp.test_utils import make_mocked_request

from custom_components.terramaster.share import (
    TerraMasterShareView,
    share_connection_urls,
)
from tests.test_share import _device_registry, _hass, _share


@pytest.mark.parametrize("kind", ["missing", "foreign", "no-data", "no-share"])
async def test_missing_share_returns_404(kind: str) -> None:
    """Unknown or unloaded resources never return a share page."""
    hass = _hass()
    entry = hass.config_entries.async_get_entry.return_value
    if kind == "missing":
        hass.config_entries.async_get_entry.return_value = None
    elif kind == "foreign":
        entry.domain = "other"
    elif kind == "no-data":
        entry.runtime_data.data = None
    request = make_mocked_request(
        "GET", "/api/terramaster/share?entry_id=entry-1&share=unknown"
    )
    with pytest.raises(web.HTTPNotFound):
        await TerraMasterShareView(hass).get(request)


def test_afp_url_encoding() -> None:
    """AFP uses encoded user and share names, including IPv6 literals."""
    share = replace(_share(), name="a/b & c", protocols=("afp",))
    assert share_connection_urls("fe80::1", share, "a@b") == {
        "afp": "afp://a%40b@[fe80::1]/a%2Fb%20%26%20c"
    }


async def test_hidden_share_without_protocols() -> None:
    """Untrusted folder names are escaped and inactive links are not rendered."""
    hass = _hass()
    entry = hass.config_entries.async_get_entry.return_value
    entry.runtime_data.data.shares = (
        replace(
            _share(), name="<script>alert(1)</script>", hidden=True, protocols=()
        ),
    )
    request = make_mocked_request(
        "GET", "/api/terramaster/share?entry_id=entry-1"
    )
    with (
        patch(
            "custom_components.terramaster.share.dr.async_get",
            return_value=_device_registry(),
        ),
        patch(
            "custom_components.terramaster.share.async_sign_path",
            return_value="/signed-index",
        ),
    ):
        response = await TerraMasterShareView(hass).get(request)
    assert response.status == 200
    assert "Hidden share" in response.text
    assert "No active connection protocol was detected" in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "<script>" not in response.text
    assert 'href="smb://' not in response.text
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Referrer-Policy"] == "no-referrer"
