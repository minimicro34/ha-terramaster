"""Regression tests for bundled Lovelace resource registration."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.terramaster import frontend


def _hass(mode: str | None, items: list[dict], *, loaded: bool = True) -> Mock:
    resources = Mock(
        loaded=loaded,
        async_load=AsyncMock(),
        async_items=Mock(return_value=items),
        async_update_item=AsyncMock(),
        async_create_item=AsyncMock(),
    )
    data = (
        {"lovelace": SimpleNamespace(resource_mode=mode, resources=resources)}
        if mode is not None
        else {}
    )
    hass = Mock(data=data)
    hass.http.async_register_static_paths = AsyncMock()
    return hass


@pytest.mark.parametrize("mode", [None, "yaml"])
async def test_manual_resource_mode(mode: str | None) -> None:
    """Manual resource mode only exposes the static card path."""
    hass = _hass(mode, [])
    await frontend.async_register_card(hass)
    await frontend.async_register_card(hass)
    hass.http.async_register_static_paths.assert_awaited_once()
    paths = hass.http.async_register_static_paths.await_args.args[0]
    assert paths[0].url_path == frontend._CARD_PATH
    assert paths[0].path.endswith("www/terramaster-card.js")
    assert paths[0].cache_headers is False
    if mode is not None:
        hass.data["lovelace"].resources.async_create_item.assert_not_awaited()


async def test_concurrent_registration() -> None:
    """Two entries register the path and storage resource only once."""
    items: list[dict] = []
    hass = _hass("storage", items, loaded=False)
    resources = hass.data["lovelace"].resources

    async def create(item: dict) -> None:
        items.append({"id": "card", **item})

    async def load() -> None:
        resources.loaded = True

    resources.async_create_item.side_effect = create
    resources.async_load.side_effect = load
    await asyncio.gather(
        frontend.async_register_card(hass), frontend.async_register_card(hass)
    )
    hass.http.async_register_static_paths.assert_awaited_once()
    resources.async_load.assert_awaited_once()
    resources.async_create_item.assert_awaited_once_with(
        {"url": frontend._CARD_URL, "res_type": "module"}
    )
    resources.async_update_item.assert_not_awaited()


@pytest.mark.parametrize(
    ("url", "resource_type"),
    [(frontend._CARD_PATH + "?v=old", "module"), (frontend._CARD_URL, "css")],
)
async def test_update_resource(url: str, resource_type: str) -> None:
    """An outdated URL or resource type is repaired without duplication."""
    hass = _hass("storage", [{"id": "old", "url": url, "res_type": resource_type}])
    resources = hass.data["lovelace"].resources
    await frontend.async_register_card(hass)
    resources.async_update_item.assert_awaited_once_with(
        "old", {"url": frontend._CARD_URL, "res_type": "module"}
    )
    resources.async_create_item.assert_not_awaited()


async def test_duplicate_resources(caplog: pytest.LogCaptureFixture) -> None:
    """Existing duplicate resources are reported, not silently deleted."""
    hass = _hass(
        "storage",
        [
            {"id": "a", "url": frontend._CARD_URL, "res_type": "module"},
            {"id": "b", "url": frontend._CARD_URL, "res_type": "module"},
        ],
    )
    resources = hass.data["lovelace"].resources
    await frontend.async_register_card(hass)
    assert "Duplicate TerraMaster card resources" in caplog.text
    resources.async_create_item.assert_not_awaited()
    resources.async_update_item.assert_not_awaited()
    resources.async_delete_item.assert_not_called()
