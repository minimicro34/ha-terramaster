"""Regression tests for incomplete and malformed NAS samples."""

import pytest

from custom_components.terramaster.api import TerraMasterApiClient
from custom_components.terramaster.api.parsers import (
    as_float,
    as_int,
    percentage,
    sync_progress,
)


@pytest.mark.parametrize("value", [None, "", "invalid"])
def test_missing_numeric_values(value: str | None) -> None:
    """Missing and malformed measurements never become zero implicitly."""
    assert as_int(value) is None
    assert as_int(value, default=17) == 17
    assert as_float(value) is None


@pytest.mark.parametrize(
    ("value", "expected"),
    [(None, None), ("none", None), ("bad", None), ("bad/10", None),
     ("1/0", None), ("25/100", 25.0), ("110/100", 100.0)],
)
def test_sync_progress(value: str | None, expected: float | None) -> None:
    """RAID sync progress is bounded and absent when not measurable."""
    assert sync_progress(value) == expected


def test_percentage_bounds() -> None:
    """Zero capacity is unknown while genuine zero usage is numeric."""
    assert percentage(0, 0) is None
    assert percentage(0, 10) == 0.0
    assert percentage(-1, 10) == 0.0
    assert percentage(11, 10) == 100.0


def test_malformed_optional_rows() -> None:
    """Malformed rows do not discard the basic snapshot or valid rows."""
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    data = client._parse_output(
        "hostname=test-nas\n"
        "disk=/dev/md0 invalid 500 /Volume1\n"
        'lsblk=NAME="broken\n'
        "physical_disk=sdb|WD Red||running|invalid\n"
        "network=broken\n"
        "network=eth1|up|1000|invalid|1\n"
        "network=eth0|up|1000|1|2\n"
        "cpu_core=broken\n"
        "cpu_core=cpu1 invalid\n"
        "cpu_core=cpu0 1 0 1 8\n"
        "share=broken\n"
        "listener=broken\n"
        "listener=tcp|0.0.0.0:invalid|telnetd\n"
        "filesystem=/dev/root|ext4|100|10|90|/\n"
    )
    assert data.hostname == "test-nas"
    assert data.disk_usage is None
    assert not data.disks
    assert not data.volumes
    assert not data.shares
    assert [network.name for network in data.networks] == ["eth0"]
    assert [core.name for core in data.cpu_cores] == ["cpu0"]
    assert data.services[0].enabled is True
    assert data.services[1].enabled is None


def test_counters_reset_and_recover() -> None:
    """A reboot or invalid sample cannot create a negative throughput."""
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    times = iter([1.0, 2.0, 2.0, 3.0, 4.0, 5.0])
    client._clock = lambda: next(times)
    samples = [
        ("100 0 50 850", 1_000_000),
        ("10 0 5 85", 100),
        ("10 0 5 85", 200),
        ("1 2", 300),
        ("invalid", 400),
        ("20 0 10 170", 500),
    ]
    snapshots = [
        client._parse_output(
            f"hostname=test-nas\ncpu={cpu}\n"
            f"network=eth0|up|1000|{counter}|{counter}\n"
        )
        for cpu, counter in samples
    ]
    assert snapshots[0].cpu_usage is None
    assert snapshots[1].cpu_usage is None
    assert snapshots[1].networks[0].receive_rate is None
    assert snapshots[2].networks[0].receive_rate is None
    assert snapshots[3].cpu_usage is None
    assert snapshots[4].cpu_usage is None
    assert snapshots[5].cpu_usage == 15.0
    assert snapshots[5].networks[0].receive_rate == 0.001
