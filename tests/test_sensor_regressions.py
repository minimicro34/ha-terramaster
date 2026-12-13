"""Regression tests for registry reconciliation and sensor availability."""

from dataclasses import replace
from hashlib import sha256
from unittest.mock import Mock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from pytest_homeassistant.common import MockConfigEntry

from custom_components.terramaster.api import TerraMasterApiClient
from custom_components.terramaster.const import DOMAIN
from custom_components.terramaster.coordinator import (
    TerraMasterDataUpdateCoordinator,
)
from custom_components.terramaster.sensor import async_setup_entry

SAMPLE = (
    "hostname=test-nas\n"
    "cpu_core=cpu0 50 0 25 425\n"
    "physical_disk=sdb|WD Red|serial1|running|1953525168\n"
    "smart=sdb|241 Total_LBAs_Written 0x0032 100 100 000 Old_age Always - 1024\n"
    "smart=sdb|242 Total_LBAs_Read 0x0032 100 100 000 Old_age Always - 2048\n"
    "share=public|/mnt/public|md0|public|0|0|smb\n"
    "listeners_available=1\n"
)


def _entry(hass: HomeAssistant, host: str) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title=host,
        unique_id=f"{host}:22",
        data={
            "host": host,
            "port": 22,
            "username": "user",
            "password": "password",
        },
    )
    entry.add_to_hass(hass)
    return entry


@pytest.mark.parametrize("supported", [True, None])
async def test_legacy_counter_reconciliation(
    hass: HomeAssistant, supported: bool | None
) -> None:
    """Migrate known counters, preserve unknown ones and isolate other NASes."""
    entry = _entry(hass, "nas.local")
    other = _entry(hass, "other.local")
    data = TerraMasterApiClient("nas.local", 22, "user", "password")._parse_output(
        SAMPLE
    )
    disk = data.disks[0]
    disk = replace(
        disk,
        total_read_supported=supported,
        total_read=disk.total_read if supported else None,
    )
    coordinator = TerraMasterDataUpdateCoordinator(hass, Mock())
    coordinator.async_set_updated_data(replace(data, disks=(disk,)))
    entry.runtime_data = coordinator
    registry = er.async_get(hass)
    legacy = f"{entry.unique_id}_disk_sdb_total_read"
    original = registry.async_get_or_create(
        "sensor", DOMAIN, legacy, config_entry=entry
    )
    stale = registry.async_get_or_create(
        "sensor", DOMAIN, f"{legacy}_oldhash", config_entry=entry
    )
    other_counter = registry.async_get_or_create(
        "sensor", DOMAIN, f"{other.unique_id}_disk_sdb_total_read", config_entry=other
    )
    foreign = registry.async_get_or_create(
        "sensor", "other_integration", "unrelated_memory_total",
        entity_category=EntityCategory.DIAGNOSTIC,
    )
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.unique_id)},
        configuration_url="http://nas.local/legacy",
    )
    entities = []
    try:
        await async_setup_entry(hass, entry, entities.extend)
        updated = registry.async_get(original.entity_id)
        assert updated is not None
        suffix = sha256(b"serial1").hexdigest()[:16]
        expected = f"{legacy}_{suffix}" if supported else legacy
        assert updated.unique_id == expected
        assert updated.entity_id == original.entity_id
        assert registry.async_get(other_counter.entity_id) == other_counter
        assert registry.async_get(foreign.entity_id) == foreign
        assert device_registry.async_get(device.id).configuration_url is None
        counter = next(entity for entity in entities if entity.unique_id == expected)
        if supported:
            assert registry.async_get(stale.entity_id) is None
            assert counter.native_value is not None
        else:
            assert registry.async_get(stale.entity_id) is not None
            assert counter.native_value is None
            assert not counter.available
    finally:
        await coordinator.async_shutdown()


async def test_sensor_availability(hass: HomeAssistant) -> None:
    """Real zero values differ from absent objects and unknown service state."""
    entry = _entry(hass, "nas.local")
    client = TerraMasterApiClient("nas.local", 22, "user", "password")
    data = client._parse_output(SAMPLE)
    data = replace(data, cpu_cores=(replace(data.cpu_cores[0], usage=0.0),))
    coordinator = TerraMasterDataUpdateCoordinator(hass, Mock())
    coordinator.async_set_updated_data(data)
    entry.runtime_data = coordinator
    entities = []
    try:
        await async_setup_entry(hass, entry, entities.extend)
        by_id = {entity.unique_id: entity for entity in entities}
        cpu = by_id[f"{entry.unique_id}_cpu0_usage"]
        ssh = by_id[f"{entry.unique_id}_ssh_service"]
        telnet = by_id[f"{entry.unique_id}_telnet_service"]
        disk = by_id[f"{entry.unique_id}_disk_sdb_model"]
        role = by_id[f"{entry.unique_id}_disk_sdb_role"]
        assert cpu.available and cpu.native_value == 0.0
        assert ssh.available and ssh.native_value == "enabled"
        assert ssh.extra_state_attributes == {"ports": [22], "protocols": ["tcp"]}
        assert telnet.available and telnet.native_value == "disabled"
        assert role.extra_state_attributes is None
        coordinator.async_set_updated_data(
            replace(data, disks=(), cpu_cores=(), services=(), shares=())
        )
        for entity in (cpu, ssh, telnet, disk):
            assert not entity.available
            assert entity.native_value is None
        assert ssh.extra_state_attributes is None
        assert disk.extra_state_attributes is None
    finally:
        await coordinator.async_shutdown()
