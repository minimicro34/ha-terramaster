# Contributing to TerraMaster TOS for Home Assistant

Thank you for your interest in contributing to TerraMaster TOS for Home Assistant.

## Development setup

Clone the repository:

```bash
git clone https://github.com/minimicro34/ha-terramaster.git
cd ha-terramaster
```

Create an isolated Python environment and install the test dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements_test.txt
```

Use Python 3.14, matching the CI workflow. Use Node.js 24 LTS for the bundled Lovelace card tests, matching CI.

## Validation

Before submitting a change, run:

```bash
make check PYTHON=python
```

All checks must pass before submitting a pull request. Python coverage must remain at or above **90%**. The generated `coverage.xml` report is local and is not committed.

GitHub Actions also runs:

- Ruff
- mypy
- pytest with a minimum 90% Python coverage threshold
- JavaScript syntax and Node.js card tests
- Home Assistant Hassfest
- HACS validation

## Home Assistant compatibility

The development environment uses the official `pytest-homeassistant` plugin.
Install dependencies with Python 3.14 in an isolated virtual environment:

```bash
python -m pip install -r requirements_test.txt
```

For a specific Home Assistant version, install matching versions of both
`homeassistant` and `pytest-homeassistant` alongside the development requirements.

The independent **Home Assistant compatibility** workflow runs daily according to the schedule defined in `.github/workflows/compatibility.yml`, manually and on applicable pull requests, testing Stable, Previous, Beta, fixed Minimum (Home Assistant 2026.11.0) and conditional Baseline when matching environments are available. Scheduled tests may be skipped if the same environment and commit have already passed. See the [generated compatibility report](https://github.com/minimicro34/ha-terramaster/blob/compatibility-report/COMPATIBILITY.md) for tested commits, exact versions, statuses, test counts and informative coverage. NOT TESTED and SKIPPED are not new successful validations. Normal CI, its 90% coverage gate, HACS and Hassfest remain authoritative. The compatibility workflow does not publish releases.

## Releases

Maintainers prepare the release version in `custom_components/terramaster/manifest.json`, add the corresponding version and comparison reference to `CHANGELOG.md`, and update the README where applicable.

After merging the validated changes into `main`, use the **Signed release** GitHub Actions workflow. The version input must include the leading `v` and match the manifest; the prerelease flag must match the tag. Run with `dry_run` enabled to verify signing and generated notes without publishing, then disable it to publish the signed tag and release. The workflow derives automated validation metrics from its own test results; manual hardware validation must be documented separately and accurately.

## Translations

When adding or changing user-facing strings:

- update `custom_components/terramaster/strings.json`;
- update the corresponding files in `custom_components/terramaster/translations/`;
- keep translation keys synchronized between languages;
- do not remove existing translation keys without checking their usage.

Run the validation checks before committing translation changes.

## Pull requests

Please:

- keep changes focused and reasonably small;
- describe what the change does and why;
- include tests for new behavior or bug fixes when appropriate;
- update documentation when behavior or configuration changes;
- avoid unrelated formatting or refactoring.

For significant changes, please open an issue before submitting a pull request.

## Security

Do not report security vulnerabilities in public issues.

Please follow the instructions in [SECURITY.md](SECURITY.md).

## License

By contributing to this project, you agree that your contributions will be licensed under the [GNU General Public License v3.0 or later](LICENSE).
