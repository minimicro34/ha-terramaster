# Technical memory

This document records implementation constraints, technical discoveries and unresolved questions that should survive individual development sessions.

## Architecture reference

The integration uses local SSH polling through AsyncSSH.

- `api/client.py`: SSH connection, shell commands, parsing and metric calculations.
- `api/parsers.py`: shared parsing helpers.
- `models.py`: collected data structures.
- `coordinator.py`: Home Assistant update coordination (60-second polling).
- `sensor.py`: entity discovery, availability and registry migrations.
- `share.py`: authenticated share views and storage resolution.
- `frontend.py` and `www/terramaster-card.js`: bundled dashboard.
- `diagnostics.py`: diagnostic export and redaction.

## SSH and TOS compatibility

- TOS versions differ in command availability, permissions and system metadata.
- TOS 7 can expose SMART data directly while restricting access through sudo.
- Older TOS versions may require sudo.
- Optional collection tries direct access first and falls back to sudo.
- Working collection modes are tracked independently by data category and cached for the client lifetime.
- Transient failures must remain retryable.
- Failure to collect optional metrics must not prevent basic NAS monitoring.
- Prefer explicit TOS version information over generic Linux distribution strings.
- Preserve model discovery fallbacks for older devices.

SSH host-key pinning must work with both standard and custom ports. Version 1.2.1 corrected a port-22 verification issue.

Initial setup and explicit reauthentication establish trust in the current host key. Normal polling must preserve verification when a pinned key is available.

The historical default port 9222 reflected the maintainer's own NAS configuration. The maintainer approved standard port 22 as the default for new configurations (PR #17). Existing entries must retain their saved ports; custom-port support and regression tests must remain intact. Consult the current code for the effective default.

References: PR #8, issue #10, release history and `api/client.py`.

## SMART and disk counters

### Collection

- Prefer SAT for normal ATA disks.
- Use permissive SCSI fallback when SAT does not provide usable SMART health.
- Query NVMe controllers once, through their first namespace.
- System disks may expose health information without supporting ordinary ATA metrics.

### Vendor-specific SMART RAW_VALUE suffixes

On 2026-12-27, [PR #28](https://github.com/minimicro34/ha-terramaster/pull/28) from @dkrichun identified an ATA SMART parsing failure on F4-425 with TOS 7 and Dell-OEM Seagate Exos 7E8 (ST4000NM016A-2HZ130, firmware CAJC). Some `smartctl -A` rows (attributes 194 and 190) have parenthesized vendor annotations following the numeric RAW_VALUE. The old end-of-line regex discarded them. The parser now accepts an optional final parenthesized suffix while preserving the numeric value, bare integers and existing counter handling. A regression test reproduces the reported table. The contributor reports all four disk temperatures restored on their NAS; this is community hardware evidence, not maintainer testing. Attribute 196 is absent on those drives and reallocation events may remain unavailable; do not fabricate missing metrics. The contributor's local Windows event-loop failures reportedly also reproduce on unmodified main; evaluate official CI independently.

### Lifetime counters

- SMART attributes 241 and 242 are vendor-specific.
- Accept them as LBA counters only when their names identify the expected Total LBAs Written/Read semantics.
- These recognized LBA counters use 512-byte units.
- ATA Device Statistics page 1 provides a fallback using the reported logical sector size.
- Preserve native NVMe Data Units conversion.
- Evaluate read and write capabilities independently.

| State | Meaning |
|---|---|
| `True` | Supported measurement |
| `False` | Explicitly unsupported |
| `None` | Unknown or incomplete collection |

Missing readings must not become zero or cause destructive registry cleanup.

Unsupported numeric counters are represented by capability information in the card, not by text-valued numeric sensors.

### Disk identity

Lifetime counter identities incorporate a truncated SHA-256 hash of the disk serial when available.

Preserve compatible legacy entity IDs during migration.

Legacy registry entries do not contain historical disk serials, so their original physical identity cannot be reconstructed retrospectively.

Physical disk replacement and recorder continuity still require hardware validation.

### System disk detection

The current implementation identifies disks smaller than 10 decimal GB as system disks. This is a heuristic, not a universal hardware identification mechanism.

System disks expose a restricted set of relevant entities. Avoid introducing unsupported counter placeholders or invalid temperature readings.

## RAID behavior

TerraMaster system RAID metadata may report 24 logical slots despite having fewer expected physical members.

Preserve system-array normalization to avoid false degradation warnings.

Synchronization action and synchronization progress are separate measurements. Idle synchronization progress is absent, not an active zero-percent operation.

## Entity registry

- Discover newly available storage objects and supported counters dynamically.
- Scope counter reconciliation to the relevant configuration entry and counter.
- Preserve user-selected units during registry migrations.
- Do not remove existing entities solely because a collection is incomplete.
- Preserve stable entity identities and historical statistics where possible.

## Shared-folder security

Persistent share tokens were replaced in version 1.1.2.

The `terramaster.get_share_link` action returns a signed relative URL valid for 300 seconds.

Legacy tokens and permanent device configuration URLs are removed during setup.

The bundled card requests signed links on demand and must not persist authentication tokens.

Diagnostics redact configuration credentials, host keys, disk serials and share names and paths. Diagnostic exports and logs must still be reviewed before publication.

## Hardware evidence

| Hardware | TOS | Evidence |
|---|---|---|
| F2-210 | 4.2.41 | Maintainer hardware testing |
| F4-425 | 7.0.1536 | Community testing of TOS 7 development code |
| F7-424 Pro | 7.0.1536 | Community validation of the port-22 SSH fix |
| F4-425 Plus / Pro | TOS 7 | NVMe support implemented; hardware validation pending |

Do not extrapolate these reports to all TerraMaster models or TOS releases.

## Open investigations and follow-up

- Obtain additional TOS 7 feedback after the latest SMART and dashboard changes.
- Validate physical disk replacement and recorder continuity on hardware.
- Review the system-disk capacity heuristic if incompatible hardware is reported.
- Review the README reference to SSH-key authentication against the current password-based connection implementation.

## CI and release lessons

During the issue-form rollout, several HACS checks failed on pull requests with `Not Found`, while post-merge checks passed.

Early branch deletion was suspected but not conclusively established as the cause.

## Home Assistant compatibility

External deprecation warnings from the HA HTTP server and backoff have been observed; consult current logs rather than assuming they persist.
Automated compatibility validates selected environments; the supported minimum is an explicit maintainer policy, not proof that older versions are incompatible. Hardware validation remains separate.

For permanent validation, support and release rules, see AGENTS.md and CONTRIBUTING.md. Consult the generated [COMPATIBILITY.md](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md) for automated results rather than recording changing CI metrics here.

### Home Assistant Bluetooth test dependencies

On 2026-12-21, SPC FlexC's unchanged integration failed in the Home Assistant test fixtures after habluetooth 10 removed `habluetooth.util.recover_adapter`. The older official pytest environments patch this symbol even for non-Bluetooth integrations. Following [SPC FlexC PR #69](https://github.com/minimicro34/ha-spc-flexc/pull/69), use `pytest-homeassistant[bluetooth]` so each matching plugin selects its own Bluetooth dependencies instead of a project-wide habluetooth pin. Home Assistant corrected the fixture in [core #199287](https://github.com/home-assistant/core/pull/199287) and moved the session-wide Bluetooth requirements into the plugin's base dependencies in [core #199302](https://github.com/home-assistant/core/pull/199302). Changes to the compatibility workflow, development requirements, any Python file within the integration (including nested modules), or the integration manifest trigger the compatibility matrix on pull requests. Documentation-only and JavaScript-only changes do not trigger it by themselves. Runtime requirements, supported versions and coverage thresholds are unchanged.
