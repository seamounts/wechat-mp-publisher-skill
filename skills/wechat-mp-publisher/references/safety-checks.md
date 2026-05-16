# Safety Checks

## Before Live API Calls

Run:

```bash
python3 scripts/wechat_mp.py config-check
```

For token verification:

```bash
python3 scripts/wechat_mp.py config-check --token-check
```

## Before Draft Creation

Run:

```bash
python3 scripts/validate_article.py article.md --target draft --cover-media-id MEDIA_ID
python3 scripts/wechat_mp.py draft-add draft.json --dry-run
```

## Before Publish

Do not publish from memory. Fetch or list the draft first, then summarize:

- title
- media ID
- digest
- whether this action will submit the article for publishing

Only then run:

```bash
python3 scripts/wechat_mp.py publish-submit MEDIA_ID --confirm
```

## High-Risk Actions

These commands require explicit user intent:

- `draft-delete`
- `publish-submit`

Do not bundle them with unrelated cleanup or formatting commands.

