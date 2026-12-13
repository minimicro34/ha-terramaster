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

Maintain at least 90% Python test coverage and run the JavaScript card tests.

Distinguish automated tests, maintainer hardware tests and community hardware reports. Never claim hardware validation that has not actually occurred.

## Home Assistant compatibility policy

- The maintainer defines the supported minimum, currently Home Assistant 2026.11.0. Keep the fixed Minimum channel, `hacs.json` and user-facing documentation aligned; changing the support policy requires maintainer approval. Older versions outside the policy are not thereby proven incompatible.
- Stable tracks the latest stable release; Previous tracks the latest stable release of the preceding monthly series; Beta tracks the next published prerelease of a later monthly series. Baseline is the newest discovered matching stable pair, added conditionally when it is not already a target.
- Use matching Home Assistant and official `pytest-homeassistant` versions on Python 3.14. Normal CI uses Python 3.14 and Node.js 24.
- Compatibility discovery runs daily according to the schedule defined in `.github/workflows/compatibility.yml`. The workflow also supports manual dispatch and runs on pull requests that change the compatibility workflow. Manual and applicable PR runs execute the available matrix. Scheduled runs may skip tests when all available channel/HA targets have previously passed actual Python compatibility tests on the same commit. This does not verify the identity of every installed dependency.
- Consult the generated report and corresponding Actions jobs before claiming compatibility; verify the tested commit, versions and actual test execution. Distinguish PASSED, FAILED, NOT TESTED and SKIPPED. A skipped run is not a new successful validation.
- Matrix Python line coverage is informative, not a blocking threshold. Compare equivalent test suites and coverage scopes on the same commit; normal CI coverage gates remain authoritative.
- Preserve meaningful tests and keep warnings visible. Known external dependency warnings do not by themselves invalidate passing tests; investigate new or materially worsening warnings. Do not weaken tests or suppress warnings merely to obtain a passing CI.
- Automated compatibility, maintainer support policy and real-hardware validation are distinct. Never infer hardware validation from automated tests.

## GitHub and releases

- Use dedicated branches and focused pull requests targeting `main`. Keep unrelated changes separate.
- Make changes and merge only within the explicitly approved scope; obtain maintainer approval before expanding it. Verify the diff and exact latest PR head; wait for every applicable CI, Compatibility, Hassfest and HACS check to complete successfully, including documentation-only PRs. Do not treat unavailable matrix targets as tested.
- Use squash merges and preserve automatic branch deletion. Verify the resulting default-branch CI and branch deletion after merging.
- Preserve the existing Signed release workflow, GPG signing, permitted release branches, version/tag formats and release-note conventions. Follow the repository-specific release procedure; verify manifest, tag, changelog and validation requirements.
- A dry-run is mandatory when changing the signing or publication process. It is not mandatory for each release when the signed workflow is unchanged and already performs all necessary validation. Use the dry-run procedure described in CONTRIBUTING.md when required by this policy or requested by the maintainer.
- Internal CI or documentation changes do not automatically require a new version. Do not publish releases or modify repository settings without maintainer approval.

## Knowledge maintenance

- `AGENTS.md`: persistent agent instructions and project rules.
- `MEMORY.md`: manually maintained technical decisions, verified observations, constraints and open investigations. Update it when significant publishable technical knowledge changes; record evidence and uncertainty. Preserve project-specific knowledge without duplicating the README, changelog, source code or contribution procedures.
- `CONTRIBUTING.md`: operational development, validation and release procedures.
- [`COMPATIBILITY.md`](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md): automatically generated compatibility history on the dedicated `compatibility-report` branch, including tested commits, environment versions, statuses, available JUnit counts and measured coverage.

Do not copy changing CI results, test counts or measured coverage into AGENTS.md or MEMORY.md. Preserve historical technical evidence and required thresholds. Do not manually edit the generated compatibility report. Monitoring remains read-only.

Create additional documentation only when it provides lasting technical value.
