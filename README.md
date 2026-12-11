# IMPulse Messengers

Python libraries provide the Slack, Mattermost, Telegram and Pachca integrations for IMPulse
through the existing `impulse.messengers` entry points.

See the provider's setup, supported features and platform limitations:

- [Pachca](packages/impulse-pachca/README.md)

Install the library into IMPulse's Python 3.12 environment, then set `messenger.type`
to its registered name (`pachca`). IMPulse supplies
`impulse_messenger_api`; these packages use that contract without importing core internals.

## Build

Build one library as a wheel and a source distribution:

```sh
uv build --package impulse-slack
uv build --package impulse-mattermost
uv build --package impulse-telegram
uv build --package impulse-pachca
```

## Verify

Run integration and regression tests from the IMPulse core repository.
Keep provider-specific validation checks temporary and outside this repository.

```sh
uv sync --all-packages --group dev
uv run --no-sync ruff check packages/
```

Temporary provider checks use mocked HTTP responses. Live bot installation, permissions, message rendering,
notifications, button delivery and OAuth login must also be checked in each target workspace.
