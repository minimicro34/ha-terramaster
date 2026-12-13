"""Regression tests for configuration errors and explicit reauthentication."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry

from custom_components.terramaster.api.exceptions import (
    TerraMasterAuthenticationError,
    TerraMasterCommandError,
    TerraMasterConnectionError,
)
from custom_components.terramaster.config_flow import TerraMasterConfigFlow
from custom_components.terramaster.const import CONF_HOST_KEY, DOMAIN

CREDENTIALS = {
    CONF_HOST: "nas.local",
    CONF_PORT: 9222,
    CONF_USERNAME: "user",
    CONF_PASSWORD: "password",
}

ERRORS = [
    (TerraMasterAuthenticationError, "invalid_auth"),
    (TerraMasterConnectionError, "cannot_connect"),
    (TerraMasterCommandError, "unknown"),
]


@pytest.mark.parametrize(("exception", "message"), ERRORS)
async def test_user_errors(
    hass: HomeAssistant, exception: type[Exception], message: str
) -> None:
    """A failed SSH connection keeps the form open with the correct error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    with patch(
        "custom_components.terramaster.config_flow."
        "TerraMasterApiClient.async_test_connection",
        side_effect=exception("failure"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], CREDENTIALS
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": message}
    assert not hass.config_entries.async_entries(DOMAIN)


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="nas.local",
        data=CREDENTIALS | {CONF_HOST_KEY: "old-key"},
        unique_id="nas.local:9222",
    )
    entry.add_to_hass(hass)
    return entry


async def _start_reauth(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={
            "source": config_entries.SOURCE_REAUTH,
            "entry_id": entry.entry_id,
        },
        data=dict(entry.data),
    )


@pytest.mark.parametrize(("exception", "message"), ERRORS)
async def test_reauth_errors(
    hass: HomeAssistant, exception: type[Exception], message: str
) -> None:
    """Failed reauthentication preserves the current credentials and host key."""
    entry = _entry(hass)
    original = dict(entry.data)
    result = await _start_reauth(hass, entry)
    assert result["step_id"] == "reauth_confirm"
    with patch(
        "custom_components.terramaster.config_flow."
        "TerraMasterApiClient.async_test_connection",
        side_effect=exception("failure"),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "new-user", CONF_PASSWORD: "new-password"},
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": message}
    assert dict(entry.data) == original


async def test_reauth_updates_key(hass: HomeAssistant) -> None:
    """Explicit reauthentication accepts the new key and preserves the port."""
    entry = _entry(hass)
    result = await _start_reauth(hass, entry)
    with (
        patch("custom_components.terramaster.config_flow.TerraMasterApiClient")
        as client,
        patch.object(hass.config_entries, "async_reload", return_value=True),
    ):
        client.return_value.async_test_connection = AsyncMock(return_value="new-key")
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_USERNAME: "new-user", CONF_PASSWORD: "new-password"},
        )
        await hass.async_block_till_done()
    client.assert_called_once_with(
        host="nas.local", port=9222, username="new-user", password="new-password"
    )
    client.return_value.async_test_connection.assert_awaited_once()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == CREDENTIALS | {
        CONF_USERNAME: "new-user",
        CONF_PASSWORD: "new-password",
        CONF_HOST_KEY: "new-key",
    }


async def test_missing_reauth_entry(hass: HomeAssistant) -> None:
    """An entry removed during reauthentication cannot be modified."""
    flow = TerraMasterConfigFlow()
    flow.hass = hass
    flow.context = {"entry_id": "missing"}
    result = await flow.async_step_reauth({})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_entry_missing"
