"""Regression tests for the SSH client lifecycle."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import asyncssh
import pytest

from custom_components.terramaster.api import TerraMasterApiClient
from custom_components.terramaster.api.exceptions import (
    TerraMasterAuthenticationError,
    TerraMasterCommandError,
    TerraMasterConnectionError,
    TerraMasterHostKeyError,
)


def _connection() -> Mock:
    return Mock(run=AsyncMock(), wait_closed=AsyncMock())


@pytest.mark.parametrize("has_key", [True, False])
async def test_connection_discovery(
    monkeypatch: pytest.MonkeyPatch, has_key: bool
) -> None:
    """Discovery exports the server key and always closes the connection."""
    key = asyncssh.generate_private_key("ssh-ed25519")
    connection = _connection()
    connection.get_server_host_key.return_value = key if has_key else None
    connect = AsyncMock(return_value=connection)
    monkeypatch.setattr(asyncssh, "connect", connect)
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    if has_key:
        assert await client.async_test_connection() == (
            key.export_public_key().decode().strip()
        )
    else:
        with pytest.raises(TerraMasterHostKeyError, match="did not provide"):
            await client.async_test_connection()
    assert connect.await_args.kwargs["known_hosts"] is None
    connection.close.assert_called_once()
    connection.wait_closed.assert_awaited_once()


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (asyncssh.PermissionDenied("denied"), TerraMasterAuthenticationError),
        (TimeoutError("timeout"), TerraMasterConnectionError),
        (OSError("unreachable"), TerraMasterConnectionError),
    ],
)
async def test_connect_failure(
    monkeypatch: pytest.MonkeyPatch, error: Exception, expected: type[Exception]
) -> None:
    """Connection failures preserve the error category."""
    monkeypatch.setattr(asyncssh, "connect", AsyncMock(side_effect=error))
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    with pytest.raises(expected):
        await client.async_test_connection()


async def test_collect_snapshot(monkeypatch: pytest.MonkeyPatch) -> None:
    """Normal polling uses the pinned key and parses the real collector output."""
    connection = _connection()
    connection.run.side_effect = [
        SimpleNamespace(
            exit_status=0, stdout=b"hostname=nas\ntos_version=7.0.1536\n"
        ),
        SimpleNamespace(
            exit_status=0,
            stdout="model=F4-425\nsmart=sdb|PASSED\nshare=public|/mnt/public|"
            "md0|public|0|0|smb\n",
        ),
    ]
    key = asyncssh.generate_private_key("ssh-ed25519").export_public_key().decode()
    connect = AsyncMock(return_value=connection)
    monkeypatch.setattr(asyncssh, "connect", connect)
    client = TerraMasterApiClient("nas.local", 22, "user", "password", key.strip())
    data = await client.async_get_data()
    assert data.hostname == "nas"
    assert data.model == "F4-425"
    assert data.tos_version == "7.0.1536"
    assert data.shares[0].name == "public"
    assert connect.await_args.kwargs["known_hosts"] is not None
    assert connection.run.await_count == 2
    assert connection.run.await_args.kwargs["input"] is None
    connection.close.assert_called_once()
    connection.wait_closed.assert_awaited_once()


@pytest.mark.parametrize("stderr", [b"permission denied", None])
async def test_command_error(
    monkeypatch: pytest.MonkeyPatch, stderr: bytes | None
) -> None:
    """A failed mandatory command aborts instead of returning partial data."""
    connection = _connection()
    connection.run.return_value = SimpleNamespace(exit_status=1, stderr=stderr)
    monkeypatch.setattr(asyncssh, "connect", AsyncMock(return_value=connection))
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    message = "permission denied" if stderr else "Command exited with 1"
    with pytest.raises(TerraMasterCommandError, match=message):
        await client.async_get_data()
    connection.run.assert_awaited_once()
    connection.close.assert_called_once()
    connection.wait_closed.assert_awaited_once()


async def test_collection_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Polling closes the connection on a transport error."""
    connection = _connection()
    connection.run.side_effect = TimeoutError("timeout")
    monkeypatch.setattr(asyncssh, "connect", AsyncMock(return_value=connection))
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    with pytest.raises(TerraMasterConnectionError, match="timeout"):
        await client.async_get_data()
    connection.close.assert_called_once()
    connection.wait_closed.assert_awaited_once()


async def test_optional_mode_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    """A later poll can switch SMART access from direct to sudo."""
    connection = _connection()
    basic = SimpleNamespace(exit_status=0, stdout="hostname=nas\n")
    direct = SimpleNamespace(
        exit_status=0, stdout="model=F4-425\nsmart=sdb|PASSED\nshare=public\n"
    )
    partial = SimpleNamespace(
        exit_status=0, stdout="model=F4-425\nsmart_permission_denied=sdb\n"
        "smart=sdb|PASSED\nshare=public\n"
    )
    sudo = SimpleNamespace(exit_status=0, stdout="smart=sdb|PASSED\n")
    connection.run.side_effect = [basic, direct, basic, partial, sudo]
    monkeypatch.setattr(asyncssh, "connect", AsyncMock(return_value=connection))
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    await client.async_get_data()
    assert client._privileged_modes["smart"] == "direct"
    await client.async_get_data()
    assert client._privileged_modes == {
        "smart": "sudo", "share": "direct", "model": "direct"
    }
    assert connection.run.await_args.kwargs["input"] == "password\n"


async def test_partial_smart_remains_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SMART health plus a permission marker is not a successful collection."""
    connection = _connection()
    basic = SimpleNamespace(exit_status=0, stdout="hostname=nas\n")
    partial = SimpleNamespace(
        exit_status=0,
        stdout="model=F4-425\nsmart_permission_denied=sdb\n"
        "smart=sdb|PASSED\nshare=public\n",
    )
    denied = SimpleNamespace(exit_status=1, stderr="denied")
    connection.run.side_effect = [basic, partial, denied]
    monkeypatch.setattr(asyncssh, "connect", AsyncMock(return_value=connection))
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    result = await client.async_get_data()
    assert result.hostname == "nas"
    assert client._privileged_modes["smart"] is None
