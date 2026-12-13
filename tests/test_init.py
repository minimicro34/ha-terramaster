"""Regression tests for entry lifecycle and signed share links."""

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
import voluptuous as vol

from custom_components.terramaster import (
    GET_SHARE_LINK,
    async_setup,
    async_setup_entry,
    async_unload_entry,
)
from custom_components.terramaster.const import DOMAIN, PLATFORMS


def _entry(entry_id: str = "nas1", *, loaded: bool = True) -> SimpleNamespace:
    entry = SimpleNamespace(
        entry_id=entry_id,
        data={
            "host": "nas.local",
            "port": 9222,
            "username": "user",
            "password": "password",
            "host_key": "pinned-key",
            "share_token": "old-token",
        },
    )
    if loaded:
        entry.runtime_data = SimpleNamespace(
            data=SimpleNamespace(shares=(SimpleNamespace(name="My share"),))
        )
    return entry


async def test_signed_share_links() -> None:
    """The service signs the selected entry and share for five minutes."""
    hass = Mock()
    first = _entry()
    second = _entry("nas2")
    hass.config_entries.async_entries.return_value = [first]
    assert await async_setup(hass, {})
    hass.http.register_view.assert_called_once()
    domain, service, handler = hass.services.async_register.call_args.args
    assert (domain, service) == (DOMAIN, GET_SHARE_LINK)
    with patch(
        "custom_components.terramaster.async_sign_path",
        return_value="/signed-path",
    ) as sign:
        response = await handler(SimpleNamespace(data={}))
        assert response == {"url": "/signed-path", "expires_in": 300}
        sign.assert_called_once_with(
            hass, "/api/terramaster/share?entry_id=nas1", timedelta(minutes=5)
        )
        sign.reset_mock()
        hass.config_entries.async_entries.return_value = [first, second]
        response = await handler(
            SimpleNamespace(data={"entry_id": "nas2", "share": "My share"})
        )
        assert response == {"url": "/signed-path", "expires_in": 300}
        sign.assert_called_once_with(
            hass,
            "/api/terramaster/share?entry_id=nas2&share=My+share",
            timedelta(minutes=5),
        )
    assert first.data["share_token"] == "old-token"


@pytest.mark.parametrize(
    ("entries", "data", "message"),
    [
        ([], {}, "Specify a valid entry_id"),
        ([_entry(), _entry("nas2")], {}, "Specify a valid entry_id"),
        ([_entry()], {"entry_id": "missing"}, "Specify a valid entry_id"),
        ([_entry(loaded=False)], {}, "not loaded"),
        ([_entry()], {"share": "missing"}, "Unknown shared folder"),
    ],
)
async def test_invalid_share_links(
    entries: list, data: dict, message: str
) -> None:
    """Invalid or ambiguous targets never produce a signed link."""
    hass = Mock()
    hass.config_entries.async_entries.return_value = entries
    await async_setup(hass, {})
    handler = hass.services.async_register.call_args.args[2]
    with (
        patch("custom_components.terramaster.async_sign_path") as sign,
        pytest.raises(vol.Invalid, match=message),
    ):
        await handler(SimpleNamespace(data=data))
    sign.assert_not_called()


@pytest.mark.parametrize("legacy_token", [True, False])
async def test_entry_setup_and_unload(legacy_token: bool) -> None:
    """Setup preserves SSH settings, removes old token and forwards platforms."""
    hass = Mock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    entry = _entry(loaded=False)
    if not legacy_token:
        entry.data.pop("share_token")
    settings = {
        key: value for key, value in entry.data.items() if key != "share_token"
    }

    def update_entry(target: SimpleNamespace, *, data: dict) -> None:
        target.data = data

    hass.config_entries.async_update_entry.side_effect = update_entry
    coordinator = Mock(async_config_entry_first_refresh=AsyncMock())
    with (
        patch("custom_components.terramaster.TerraMasterApiClient") as client,
        patch(
            "custom_components.terramaster.TerraMasterDataUpdateCoordinator",
            return_value=coordinator,
        ) as create_coordinator,
        patch("custom_components.terramaster.async_register_card") as register,
    ):
        assert await async_setup_entry(hass, entry)
    assert entry.data == settings
    assert hass.config_entries.async_update_entry.call_count == int(legacy_token)
    client.assert_called_once_with(**settings)
    create_coordinator.assert_called_once_with(hass, client.return_value)
    coordinator.async_config_entry_first_refresh.assert_awaited_once()
    assert entry.runtime_data is coordinator
    register.assert_awaited_once_with(hass)
    hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry, PLATFORMS
    )
    assert await async_unload_entry(hass, entry)
    hass.config_entries.async_unload_platforms.assert_awaited_once_with(
        entry, PLATFORMS
    )


async def test_initial_refresh_failure() -> None:
    """Failed initial refresh does not expose a partially loaded entry."""
    hass = Mock()
    entry = _entry(loaded=False)
    coordinator = Mock(
        async_config_entry_first_refresh=AsyncMock(side_effect=RuntimeError("offline"))
    )
    with (
        patch("custom_components.terramaster.TerraMasterApiClient"),
        patch(
            "custom_components.terramaster.TerraMasterDataUpdateCoordinator",
            return_value=coordinator,
        ),
        patch("custom_components.terramaster.async_register_card") as register,
        pytest.raises(RuntimeError, match="offline"),
    ):
        await async_setup_entry(hass, entry)
    assert not hasattr(entry, "runtime_data")
    register.assert_not_awaited()
    hass.config_entries.async_forward_entry_setups.assert_not_called()
