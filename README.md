# Codex Usage

![Codex Usage preview](docs/assets/codex-usage-preview.svg)

Small always-on-top Windows overlay for Codex usage limits. It is built for people who keep Codex open all day and want the current session and weekly limit visible without opening another dashboard.

## Why This Exists

Codex can expose useful local rate-limit snapshots in its session logs. Codex Usage reads those local sources defensively and renders a tiny desktop strip with:

- current session usage
- weekly usage
- reset countdowns
- reset-at timestamps
- connected state
- active model and plan

No unsupported remote API calls are made. If a real percentage is unavailable, the app degrades to metadata instead of inventing a number.

## Install And Run

Requirements:

- Windows 10 or 11
- Python 3.11+
- Codex installed and signed in locally

Run from PowerShell:

```powershell
.\run_overlay.ps1
```

The launcher creates a local `.venv` if needed and installs dependencies from `requirements.txt`.

## Windows Shortcut

```powershell
.\install_shortcut.ps1
```

This creates `Codex Usage` shortcuts on the Desktop and in the Start Menu. To pin it to the taskbar, open Start, search `Codex Usage`, right-click it, and choose `Pin to taskbar`.

## Data Sources

Source priority:

1. `codex` CLI output when it returns a supported structured payload
2. latest `~/.codex/sessions/**/*.jsonl`
3. `~/.codex/auth.json`
4. `~/.codex/config.toml`

Truth model:

| Source | Classification | Used for |
| --- | --- | --- |
| supported CLI `usage_percent` | real percentage | primary usage |
| session `token_count.rate_limits.primary.used_percent` | real percentage | current session |
| session `token_count.rate_limits.secondary.used_percent` | real percentage | weekly limit |
| `auth.json` | metadata only | connected state |
| `config.toml` | metadata only | model fallback |

## Controls

- `Refresh`: request an immediate poll
- `Diag`: open diagnostics
- `Ctrl+D`: toggle diagnostics
- `Ctrl+L`: lock or unlock dragging

The default polling interval is 15 seconds.

## Development

Create an environment and install dependencies:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Smoke test the Qt window without showing it:

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe .\main.py --smoke-test
```

## Public Safety

Codex Usage only reads local files under your user profile. It does not upload usage data, credentials, session logs, or telemetry. Test fixtures use synthetic account IDs and synthetic session data.

## Limitations

- Codex session-log parsing depends on `token_count.rate_limits` entries remaining available in local JSONL logs.
- If Codex changes its local log shape, the overlay should show metadata or an unavailable state instead of a fake percentage.
- The app is currently Windows-first because it uses PySide6 desktop window behavior and PowerShell launch helpers.

## License

MIT
