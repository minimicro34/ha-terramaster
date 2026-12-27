# TerraMaster TOS for Home Assistant

Local monitoring of TerraMaster NAS devices from Home Assistant over SSH.

[![Release](https://img.shields.io/github/v/release/minimicro34/ha-terramaster)](https://github.com/minimicro34/ha-terramaster/releases)
[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5.svg)](https://www.hacs.xyz/)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2026.11%2B-41BDF5.svg)](https://www.home-assistant.io/)
[![Compatibility report](https://img.shields.io/badge/Compatibility-Report-41BDF5.svg)](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md)
[![Validate](https://github.com/minimicro34/ha-terramaster/actions/workflows/validate.yml/badge.svg)](https://github.com/minimicro34/ha-terramaster/actions/workflows/validate.yml)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20Me%20a%20Coffee-%E2%98%95-FFDD00?logo=buymeacoffee&logoColor=000000)](https://buymeacoffee.com/minimicro34)
[![License](https://img.shields.io/github/license/minimicro34/ha-terramaster)](LICENSE)

## Features

- NAS model, TOS version, Linux distribution and kernel
- Uptime, last restart, CPU, CPU cores, memory and temperature
- Physical disks and SMART health information, including system-disk fallback where supported
- Lifetime read/written totals per compatible disk from SMART or ATA Device Statistics, with power-on time in days
- RAID arrays, members, degradation, purpose and synchronization status/progress
- Volumes, capacity and usage
- Network interfaces, counters and real-time throughput
- SSH, Telnet and SNMP service detection
- Shared-folder discovery from the TOS database
- SMB, NFS and AFP protocol detection
- Secure HTML pages for all shares or one selected share
- Authenticated shared-folder information page (no persistent access token)
- Navigation between the shares index, individual share pages and NAS device
- English and French translations

The integration polls locally and does not require a cloud account.

## Requirements

- Home Assistant 2026.11.0 or newer (supported minimum), with HACS
- SSH enabled on the TerraMaster NAS
- A TOS account allowed to connect through SSH
- Administrator access through `sudo` for optional SMART, service and shared-folder details

The integration uses read-only commands. The configured password is used for SSH and, when available, read-only `sudo` collection.

## Home Assistant compatibility testing

The supported Home Assistant minimum is **2026.11.0**, validated by the fixed Minimum channel. Older versions may still work but are outside the current tested support policy. Automated compatibility checks run daily against available Home Assistant environments. See the [Home Assistant compatibility report](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md) for tested commits, versions, results, test counts and coverage. Automated results do not replace real-hardware validation.

## Installation

### HACS (recommended)

1. Open **HACS** and search for **TerraMaster TOS**.
2. Install the integration.
3. Restart Home Assistant.

### HACS custom repository (alternative)

If the integration is not yet visible in the default HACS catalog:

1. Open **HACS**.
2. Open the menu and choose **Custom repositories**.
3. Add `https://github.com/minimicro34/ha-terramaster`.
4. Select **Integration** as the category.
5. Install **TerraMaster TOS** and restart Home Assistant.

### Manual installation

Copy:

```text
custom_components/terramaster
```

to:

```text
/config/custom_components/terramaster
```

and restart Home Assistant.

## Configuration

In Home Assistant:

1. Go to **Settings → Devices & services**.
2. Select **Add integration**.
3. Search for **TerraMaster TOS**.
4. Enter the NAS address, SSH port, username and password.

The default SSH port is `22`, but any configured TOS SSH port can be used. Existing configurations retain their saved port.

The SSH host key is recorded during the first connection and checked on later connections.

## Shared folders

The shared-folder HTML view requires Home Assistant authentication. Use the `terramaster.get_share_link` action in Home Assistant Developer Tools → Actions to generate a signed link valid for five minutes. The response contains a relative `url` (append it to your Home Assistant base URL) and `expires_in: 300`. If you have multiple NAS devices, supply `entry_id`; optionally supply `share` for one folder. The former permanent **Visit** link remains disabled to avoid exposing a reusable credential.

The main **Shared folders** sensor displays the number of detected shares. Its attributes contain:

- the share names;
- all detected protocols;

Each individual shared-folder diagnostic entity keeps the detailed information:

- path, type, visibility and recycle-bin state;
- volume, RAID and filesystem;
- capacity, used space and available space in decimal GB;
- usage percentage;
- SMB, NFS and AFP URLs;

The shares index and individual share pages provide navigation back to the main NAS device. Individual share pages also provide a direct link back to the shares index.

Passwords are never included in connection URLs. SMB and AFP URLs can include the configured username so the operating system can request or reuse the password.

## Storage and SMART

Physical disks expose the storage and SMART information supported by the device.

Normal ATA disks use SAT SMART collection first. Devices that do not expose usable SMART health through SAT can fall back to permissive SCSI health collection. This is used, for example, for the TerraMaster USB system disk when supported by `smartctl`.

Lifetime totals of data read and written are exposed in gigabytes. Existing SATA SMART attributes 241/242 are accepted only when named Total LBAs Written/Read; compatible SATA drives can also provide the corresponding logical sector counters through ATA Device Statistics page 1. ATA Device Statistics values are converted using the reported logical sector size. NVMe Data Units Read/Written remain supported. Power-on time is reported in days.

Lifetime counter support is evaluated independently for reads and writes. Explicitly unsupported legacy counter entities are removed when discovered, and compatible counters can be added automatically as disks are discovered. A missing or failed collection is not treated as an unsupported counter or as zero. Existing counter entities become unavailable on missing readings. The disk model entity carries capability attributes, which the bundled card uses to show unsupported counters without creating text-valued numeric sensors.

Where a disk serial is available, counter identities distinguish detected replacements. Compatible legacy registry entries are migrated to preserve existing entity IDs. Legacy entries do not contain a previous disk serial, so the first migration cannot establish historical disk identity retrospectively. Physical replacement and recorder history behavior remain to be validated on hardware.

System disks intentionally expose only relevant storage information and SMART health; unsupported ATA counters and invalid values such as a reported `0 °C` temperature are not exposed.

## RAID arrays

RAID devices expose their level, capacity, state, members and degraded-disk count.

Synchronization is represented by two separate entities:

- **Synchronization action** reports states such as `idle`, `resync` or `recover`.
- **Synchronization progress** reports the percentage while an operation is active and `None` / `Aucune` while idle.

TerraMaster system RAID arrays are identified as TOS system or system swap where this can be determined from filesystem and mount information. TerraMaster's system-array metadata may contain 24 logical RAID slots even when only the installed physical members are expected; this metadata is normalized so it does not produce a misleading degraded-disk count in the primary Home Assistant UI.

## Devices and entities

The NAS is the main Home Assistant device. Physical disks, RAID arrays, volumes and network interfaces are represented as child devices where appropriate.

Some metrics require elevated access. The integration first tries a direct run — on newer TOS versions the shell user can read SMART data directly, while `sudo` may actually restrict device access — and falls back to `sudo` on older TOS versions. When optional privileged collection is unavailable, the basic NAS metrics continue working.

## Tested hardware

Confirmed during development:

- TerraMaster F2-210
- TOS 4.2.41

Reported by users:

- TerraMaster F4-425 with TOS 7.0.1536 (direct SMART collection without `sudo`, tested with the 1.2.0 beta development code); on TOS 7, the reporter of [PR #28](https://github.com/minimicro34/ha-terramaster/pull/28) confirmed the SMART temperature fix with Dell-OEM Seagate Exos drives.
- TerraMaster F7-424 Pro with TOS 7.0.1536: SSH port 22 fix validated by the reporter of issue #10.
- TerraMaster F4-425 Plus and Pro: NVMe monitoring support added in 1.2.0-beta1, pending hardware validation.

Other TOS 4, TOS 5, TOS 6 and TOS 7 devices may work, but should be treated as unverified until reported by users.

## Troubleshooting

### Shared folders are missing

Verify that the configured SSH user can run:

```sh
sudo sqlite3 -separator '|' /etc/base/nasdb   'SELECT foldername,mntpath,device,type,hidden,recycle FROM share;'
```

### SMART data is missing

Verify that `smartctl` is installed on the NAS and that the configured account can execute it — directly or through `sudo`, whichever works on your TOS version. The integration tries both.

SMART support depends on the disk and bridge presented by the NAS. The integration prefers SAT for normal ATA disks and only uses the permissive SCSI fallback when SAT does not provide a usable SMART health result. NVMe controllers are queried natively through their first namespace.

For missing SATA lifetime totals, inspect the read-only output of `smartctl -i -H -A -l devstat,1 -d sat /dev/sdX` (using the correct disk name and `sudo` if required). Not all disks expose Device Statistics. Redact serial numbers before sharing command output.

### Authentication or host-key error

Remove and re-add the integration only after confirming that the NAS address and SSH host key change are expected.

## Privacy and security

- Communication stays on the local network.
- No cloud service is used.
- The SSH server host key is pinned.
- Shared-folder HTML views require Home Assistant authentication and use only short-lived signed links returned by an explicit action.
- Legacy shared-folder tokens are removed from existing configuration entries at startup.
- Passwords are not exposed in entity attributes or URLs.
- Disk serial numbers are redacted from integration diagnostics.

## Development checks

Use a local virtual environment (Python 3.14):

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements_test.txt
make check PYTHON=python
```

The Python test suite requires at least **90% coverage** in CI. The XML report is generated locally as `coverage.xml`. JavaScript tests use Node.js 24 LTS in CI and are checked separately; the Python coverage percentage does not include JavaScript.

## Release history

### 1.2.4

Fix SMART temperature parsing for vendor-specific parenthesized RAW_VALUE suffixes. Thanks to [@dkrichun](https://github.com/dkrichun) for the fix and hardware validation reported in [PR #28](https://github.com/minimicro34/ha-terramaster/pull/28).

### 1.2.3

Fix lifetime counter labels and grouping in the bundled dashboard and omit system-disk counter placeholders. No changes to SMART collection or entity registry behavior.

### 1.2.2

Add ATA Device Statistics fallback and capability-aware lifetime disk counter discovery, translated unsupported-counter indicators in the bundled card, and disk serial redaction in diagnostics. Update CI and signed releases to Node.js 24 LTS.

### 1.2.1

Fix SSH host key verification on the default port (22) while preserving pinned-key validation on custom ports. Thanks to [@philou669](https://github.com/philou669) for the diagnosis and hardware testing reported in [issue #10](https://github.com/minimicro34/ha-terramaster/issues/10).

### 1.2.0

Add TOS 7 support, NVMe monitoring and supported disk lifetime read/write
counters, with adaptive privileged collection and TOS 4 regression fixes.
Thanks to [@dkrichun](https://github.com/dkrichun) for the TOS 7 contribution.
Validated on F2-210 with TOS 4.2.41 using beta2; TOS 7 testing was reported
for the original contribution, with post-fix retesting pending.

### 1.2.0-beta2 (Pre-release)

Fix privileged SMART fallback and NAS model collection regressions observed
on TOS 4.2.41. Hardware retesting succeeded on F2-210.

### 1.2.0-beta1 (Pre-release)

Experimental TOS 7 support, direct-first privileged collection
with independent SMART and shared-folder fallback, NVMe disk
monitoring, lifetime disk read/write sensors and improved TOS
version detection.

Contributed by [@dkrichun](https://github.com/dkrichun).
Tested on TOS 7; TOS 4 regression testing is in progress.

### 1.1.6

Fix the remaining deprecated Home Assistant device registry lookup in the shared-folder navigation. Update HACS installation instructions for the default catalog.

### 1.1.5

Improve localized entity discovery, native Sections grid sizing, and compact numeric readings.

### 1.1.4

Home Assistant device registry compatibility update.

### 1.1.3

Experimental bundled Lovelace NAS dashboard with collapsible detail sections, a secure signed-share-link action, JavaScript tests, and Python coverage enforcement. Released November 2026.

### 1.1.2

Replaced persistent share-page tokens with authenticated, short-lived signed links and removed legacy token exposure.

### 1.1.0

Improved SMART handling for TerraMaster system disks, expanded RAID information and system-array handling, and improved shared-folder navigation with direct access from the main NAS device.

### 1.0.0

First stable release with system, SMART, RAID, volume, network, services and shared-folder monitoring.

See [CHANGELOG.md](CHANGELOG.md) for the complete release history, with stable release entries.

## Contributing

Contributions are welcome.

Please read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting changes.

For significant changes, please open an issue before submitting a pull request.

## Contributors

Special thanks to [@dkrichun](https://github.com/dkrichun) for TOS 7 support,
NVMe monitoring and hardware testing reported in [PR #8](https://github.com/minimicro34/ha-terramaster/pull/8).

See the [GitHub contributors](https://github.com/minimicro34/ha-terramaster/graphs/contributors) for project contributions.

## Support

If you find TerraMaster TOS for Home Assistant useful and would like to support
its development, you can buy me a coffee.

<p align="center">
  <a href="https://buymeacoffee.com/minimicro34">
    <img
      src="https://github.com/appcraftstudio/buymeacoffee/raw/master/Images/snapshot-bmc-button.png"
      alt="Buy Me a Coffee"
      width="300"
    />
  </a>
</p>

Your support helps me dedicate more time to improving the integration, adding new
features, testing additional TerraMaster TOS configurations and fixing issues.

Bug reports, feature suggestions, contributions and GitHub stars are also
greatly appreciated.

Please use GitHub Issues for bug reports and feature requests.

When reporting an issue, please include whenever possible:

- TerraMaster NAS model;
- TOS version;
- TerraMaster integration version;
- Home Assistant version;
- a clear description of the problem;
- relevant Home Assistant logs;
- Home Assistant diagnostics.

For SSH or data-collection problems, please also include:

- the authentication method used (password or SSH key);
- whether the SSH connection works outside Home Assistant;
- which sensor or data category is affected;
- relevant command errors, with sensitive information redacted.

Never include passwords, SSH private keys, authentication credentials or other
sensitive NAS information.

## License

Copyright (c) 2026 minimicro34

This project is licensed under the [GNU General Public License v3.0 or later](LICENSE).

## TerraMaster Lovelace dashboard (experimental)

The integration bundles a responsive `custom:terramaster-card` dashboard, inspired by NAS management consoles. It displays available CPU, RAM, temperature, storage, SMART, RAID, volume, network, and service sensors, plus an **Open shares** button. The card does not store authentication tokens; it calls `terramaster.get_share_link` on click and opens a five-minute signed link.

In a manual dashboard card (Sections or Panel view), use:

```yaml
type: custom:terramaster-card
title: My TerraMaster NAS
# Optional legacy fallback when the entity registry is unavailable:
# entity_prefix: sensor.my_nas
# Recommended if more than one TerraMaster integration entry exists:
# entry_id: your_config_entry_id
```

In Lovelace storage mode the bundled JavaScript resource is registered automatically. For YAML-mode Lovelace, add `/terramaster/terramaster-card.js?v=<installed-version>` as a JavaScript module resource manually (replace `<installed-version>` with the version from `manifest.json`). In Sections views, the card requests the full width of its section through Home Assistant's native grid options. The actual section width is controlled by the dashboard layout; Panel views also work. No custom CSS or special YAML grid settings are required. The browser must allow opening a new tab for the signed shares link. Detail sections (disks/SMART, RAID, volumes, network, and services) are collapsed by default and retain their expanded state during refreshes. The dashboard is experimental and will be refined based on device testing.
