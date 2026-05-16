# WeChat MP Publisher Skill

Codex skill for creating, formatting, drafting, and publishing WeChat Official Account articles.

This repository contains a reusable skill under `skills/wechat-mp-publisher/`. The skill combines an agent workflow with deterministic Python helpers for:

- article workspace creation
- Markdown-to-WeChat-safe HTML rendering
- article validation
- image upload
- draft creation and management
- publish submission and publish-status checks

The default workflow is intentionally conservative: create and inspect drafts first, publish only after explicit confirmation.

## Quick Smoke Test

```bash
cd skills/wechat-mp-publisher
python3 scripts/wechat_mp.py config-check
python3 scripts/article_workspace.py inspect assets/article-template.md
python3 scripts/validate_article.py assets/article-template.md --target draft
```

## Configuration

For live WeChat API calls, provide credentials through environment variables:

```bash
export WECHAT_APPID="..."
export WECHAT_SECRET="..."
```

Or use a local JSON config at `~/.config/wechat-mp-publisher/config.json`:

```json
{
  "wechat": {
    "appid": "...",
    "secret": "..."
  }
}
```

Never commit credentials.

For project-specific testing, copy `config.example.json` to `wechat-mp-publisher.json` in the repository root and fill in real values. That file is ignored by Git. The helper also discovers `wechat-mp-publisher.json` from the current directory or any parent directory.
