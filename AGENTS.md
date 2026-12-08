# Agent instructions

## Project context

This repository provides a local SSH-based TerraMaster NAS integration for Home Assistant, including a bundled Lovelace card.

Before making changes, read:

- `MEMORY.md` — technical knowledge and known pitfalls.
- `README.md` — supported features and user-facing behavior.
- `CONTRIBUTING.md` — development, validation and release procedures.
- `CHANGELOG.md` — release history.

Treat the current implementation and tests as the source of truth for implemented behavior.

## Development rules

- Keep changes focused and avoid unrelated refactoring.
- Preserve compatibility with older TOS versions when adding support for newer devices.
- Use asynchronous Home Assistant APIs and follow existing project conventions.
- Preserve entity identities, user configuration and recorder continuity whenever possible.
- Keep numeric sensors numeric. Never replace unavailable measurements with arbitrary zero values or text.
- Do not infer hardware capabilities from missing or incomplete data.
- Keep SSH collection read-only.
- Preserve host-key verification and authenticated share access.
- Never expose credentials, tokens or sensitive device information.
- Keep translations synchronized.

## Validation

Follow `CONTRIBUTING.md` and use the existing Makefile.

```sh
make check PYTHON=python
```

Maintain at least 80% Python test coverage and run the JavaScript card tests.

Distinguish automated tests, maintainer hardware tests and community hardware reports. Never claim hardware validation that has not actually occurred.

## GitHub workflow

- Use dedicated branches and pull requests.
- Keep functional and documentation-only changes separate where practical.
- Wait for all applicable CI, Hassfest and HACS checks before merging, including documentation-only changes.
- Use squash merges and automatic branch deletion.
- Do not publish releases or modify repository settings without maintainer approval.

## Releases

Preserve the existing Signed release workflow, GPG signing and release-note conventions.

Follow the release procedure documented in `CONTRIBUTING.md`, including the dry-run step.

Documentation-only changes do not require a new integration version.

## Knowledge maintenance

Update `MEMORY.md` when significant technical discoveries, compatibility findings or architectural decisions are made.

Record evidence and uncertainty explicitly. Do not duplicate the README, changelog or source code.

Create additional documentation only when it provides lasting technical value.

Keep the documentation roles distinct:

- `AGENTS.md`: persistent instructions for agents.
- `MEMORY.md`: manually maintained technical decisions, verified observations, constraints and open investigations.
- [`COMPATIBILITY.md`](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md): automatically generated compatibility history on the dedicated `compatibility-report` branch.

Before claiming automated compatibility with a Home Assistant version, consult the report and corresponding GitHub Actions results, including the tested commit and actual test execution. Distinguish PASSED, FAILED, NOT TESTED and SKIPPED. A skipped run is not a new validation; automated tests do not establish hardware validation. Compatibility reports include non-blocking Python line coverage of the integration. Compare equivalent test suites on the same commit across HA versions. Normal CI coverage thresholds remain authoritative.

Do not duplicate changing compatibility results, test counts or measured coverage in `MEMORY.md` or `AGENTS.md`. Preserve lasting technical findings and required coverage thresholds. Do not manually edit the generated compatibility report. Monitoring remains read-only.
