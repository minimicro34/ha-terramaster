"""Regression tests for diagnostic redaction."""

from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from homeassistant.components.diagnostics import REDACTED

from custom_components.terramaster.api import TerraMasterApiClient
from custom_components.terramaster.diagnostics import async_get_config_entry_diagnostics


@pytest.mark.parametrize("with_storage", [True, False])
async def test_diagnostics_redaction(with_storage: bool) -> None:
    """All sensitive fields are redacted without changing the live snapshot."""
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    data = client._parse_output(
        "hostname=test-nas\n"
        "physical_disk=sdb|WD Red|serial-private|running|1953525168\n"
        "share=private-folder|/mnt/private-folder|md0|public|0|1|smb\n"
    )
    if not with_storage:
        data = replace(data, disks=(), shares=())
    config = {
        "host": "private-host",
        "username": "private-user",
        "password": "private-password",
        "host_key": "private-key",
        "share_token": "private-token",
        "port": 22,
    }
    entry = Mock(
        data=config,
        runtime_data=SimpleNamespace(data=data, last_update_success=False),
    )

    result = await async_get_config_entry_diagnostics(Mock(), entry)

    assert result["config_entry"] == {
        key: value if key == "port" else REDACTED for key, value in config.items()
    }
    assert result["last_update_success"] is False
    assert result["data"]["hostname"] == "test-nas"
    assert entry.runtime_data.data is data
    assert entry.data["password"] == "private-password"
    if with_storage:
        assert result["data"]["disks"][0]["serial"] == REDACTED
        assert result["data"]["shares"][0]["name"] == REDACTED
        assert result["data"]["shares"][0]["path"] == REDACTED
        assert data.disks[0].serial == "serial-private"
        assert data.shares[0].name == "private-folder"
        assert data.shares[0].path == "/mnt/private-folder"
    else:
        assert not result["data"]["disks"]
        assert not result["data"]["shares"]
