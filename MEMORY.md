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

Wait for all checks before merging, even for documentation-only changes.

The existing Signed release workflow remains authoritative for GPG signing and generated release notes.

## Home Assistant compatibility

Use the official `pytest-homeassistant` plugin with Python 3.14.
Normal CI minimum coverage: 80%.
External deprecation warnings from HA HTTP server and backoff remain visible.
Automated compatibility does not replace hardware validation or establish a minimum supported HA version.

## Automated compatibility reporting

Daily compatibility discovery runs at 06:30 UTC for Stable, Previous, Beta, a fixed Minimum and conditional Baseline. The supported minimum is Home Assistant 2026.11.0, validated by the Minimum channel; this is a support policy, not proof that earlier versions are incompatible. Scheduled tests are conditional on available matching environments and previous successful tests for the current commit. Manual and applicable PR runs remain supported.

The automated [COMPATIBILITY.md](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md) history on the dedicated branch records tested commits, HA/plugin versions, statuses and available JUnit counts. Distinguish PASSED, FAILED, NOT TESTED and SKIPPED. Compatibility reports include non-blocking Python line coverage of the integration. Compare equivalent test suites on the same commit across HA versions. Normal CI coverage thresholds remain authoritative. Consult the corresponding CI runs for current results and coverage; do not duplicate changing figures here.

Maintain this file manually for technical decisions, implementation constraints and hardware validation. Monitoring remains read-only.
