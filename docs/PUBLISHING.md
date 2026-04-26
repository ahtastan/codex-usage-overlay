# Publishing Checklist

Use this when turning the local folder into a public GitHub repository.

## Suggested Repository

- Name: `codex-usage-overlay`
- Description: `Always-on-top Windows overlay for local Codex usage limits`
- Topics: `codex`, `openai`, `usage`, `overlay`, `pyside6`, `windows`, `developer-tools`
- License: MIT
- Public URL: `https://github.com/ahtastan/codex-usage-overlay`

## Before First Push

```powershell
git init
git add .
git commit -m "Initial public release"
git branch -M main
```

Create a new empty GitHub repository, then:

```powershell
git remote add origin https://github.com/ahtastan/codex-usage-overlay.git
git push -u origin main
```

## GitHub Polish

```powershell
gh repo edit ahtastan/codex-usage-overlay `
  --description "Always-on-top Windows overlay for local Codex usage limits" `
  --homepage "https://github.com/ahtastan/codex-usage-overlay" `
  --add-topic codex `
  --add-topic openai `
  --add-topic usage-overlay `
  --add-topic pyside6 `
  --add-topic windows `
  --add-topic developer-tools `
  --enable-issues
```

## First Release Notes

Suggested title:

```text
Codex Usage v0.1.0
```

Suggested highlights:

- tiny always-on-top Windows overlay
- local-only Codex usage parsing
- current session and weekly limit bars
- reset countdowns
- defensive source labeling
- diagnostics view
- Windows shortcut installer

## Sharing Copy

```text
I built Codex Usage, a tiny always-on-top Windows overlay for local Codex usage limits. It reads local Codex session snapshots, shows current-session and weekly bars, and avoids pretending proxy data is a real quota percentage.
```

## After Publishing

- Pin the repository on your GitHub profile.
- Add the preview image to the README before sharing.
- Watch the first CI run after pushing.
- If Codex local data changes, open an issue with redacted diagnostics instead of guessing new parsing rules.
