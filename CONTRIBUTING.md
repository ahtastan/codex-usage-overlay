# Contributing

Thanks for helping improve Codex Usage.

## Local Setup

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.\.venv\Scripts\python.exe .\main.py --smoke-test
```

## Source Rules

- Do not add unsupported remote APIs.
- Keep provider parsing defensive.
- Show true percentages only when the source is a real usage percentage.
- Treat inferred values as proxies and label them clearly.
- Keep local files, account identifiers, and session logs out of commits.

## Pull Requests

Good pull requests are small, explain the data source they touch, and include a test when parsing or presentation logic changes.
