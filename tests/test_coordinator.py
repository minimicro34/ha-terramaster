"""Regression tests for coordinator failures and recovery."""

from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.terramaster.api import TerraMasterApiClient
from custom_components.terramaster.api.exceptions import (
    TerraMasterAuthenticationError,
    TerraMasterCommandError,
    TerraMasterConnectionError,
    TerraMasterHostKeyError,
)
from custom_components.terramaster.coordinator import (
    TerraMasterDataUpdateCoordinator,
)


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (TerraMasterAuthenticationError, ConfigEntryAuthFailed),
        (TerraMasterHostKeyError, ConfigEntryAuthFailed),
        (TerraMasterConnectionError, UpdateFailed),
        (TerraMasterCommandError, UpdateFailed),
    ],
)
async def test_coordinator_error_mapping(
    hass: HomeAssistant, error: type[Exception], expected: type[Exception]
) -> None:
    """Authentication and transient collection errors remain distinct."""
    client = Mock(async_get_data=AsyncMock(side_effect=error("failure")))
    coordinator = TerraMasterDataUpdateCoordinator(hass, client)
    with pytest.raises(expected, match="failure"):
        await coordinator._async_update_data()


async def test_coordinator_recovers(hass: HomeAssistant) -> None:
    """A failed refresh is followed by a successful refresh without reload."""
    data = TerraMasterApiClient("nas.local", 22, "user", "password")._parse_output(
        "hostname=test-nas\n"
    )
    client = Mock(
        async_get_data=AsyncMock(
            side_effect=[TerraMasterConnectionError("offline"), data]
        )
    )
    coordinator = TerraMasterDataUpdateCoordinator(hass, client)
    await coordinator.async_refresh()
    assert not coordinator.last_update_success
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert coordinator.data is data
    assert client.async_get_data.await_count == 2
