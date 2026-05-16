---
name: wechat-mp-publisher
description: Create, format, draft, manage, and publish WeChat Official Account articles. Use when Codex needs to turn topics, notes, or Markdown into WeChat-ready articles; generate local article workspaces; validate title, digest, cover, and image readiness; upload WeChat content or cover images; create, list, inspect, update, delete, or publish WeChat drafts; or query WeChat publish status through official API workflows.
---

# WeChat MP Publisher

Use this skill for WeChat Official Account article workflows. Default to local creation and draft preparation. Only perform live upload, draft creation, delete, or publish actions when the user explicitly asks.

## Core Workflow

1. Understand the article goal, audience, title, author, digest, cover needs, and whether the target is draft or final publish.
2. Create or inspect the local article workspace.
3. Validate article metadata and images.
4. Render local HTML or draft JSON.
5. Run `wechat_mp.py config-check` before any live WeChat API call.
6. Upload content images and cover image only when requested.
7. Create or update a draft.
8. Publish only after explicit confirmation in the current turn.

## Local Article Commands

Create a workspace:

```bash
python3 scripts/article_workspace.py init my-article --title "文章标题" --author "作者"
```

Inspect article metadata:

```bash
python3 scripts/article_workspace.py inspect articles/my-article/article.md
```

Validate before draft creation:

```bash
python3 scripts/validate_article.py articles/my-article/article.md --target draft --cover-media-id MEDIA_ID
```

Build a WeChat draft payload:

```bash
python3 scripts/article_workspace.py build-draft articles/my-article/article.md --cover-media-id MEDIA_ID --output drafts/my-article.json
```

Generate a local preview:

```bash
python3 scripts/article_workspace.py preview articles/my-article/article.md --output previews/my-article.html
```

## WeChat API Commands

Check configuration:

```bash
python3 scripts/wechat_mp.py config-check
python3 scripts/wechat_mp.py config-check --token-check
```

Upload a content image for article body HTML:

```bash
python3 scripts/wechat_mp.py upload-image path/to/image.png --purpose content
```

Upload a cover image as permanent material:

```bash
python3 scripts/wechat_mp.py upload-image path/to/cover.png --purpose cover
```

Create a draft:

```bash
python3 scripts/wechat_mp.py draft-add drafts/my-article.json --dry-run
python3 scripts/wechat_mp.py draft-add drafts/my-article.json
```

Manage drafts:

```bash
python3 scripts/wechat_mp.py draft-list --offset 0 --count 20
python3 scripts/wechat_mp.py draft-get MEDIA_ID
python3 scripts/wechat_mp.py draft-delete MEDIA_ID --confirm
```

Publish and check status:

```bash
python3 scripts/wechat_mp.py publish-submit MEDIA_ID --confirm
python3 scripts/wechat_mp.py publish-status PUBLISH_ID
```

## Safety Rules

- Never call `publish-submit` without the user explicitly confirming the target draft in the current turn.
- Never call `draft-delete` without `--confirm` and a clear target summary.
- Prefer `--dry-run` before live draft creation.
- Mask credentials and tokens in user-facing output.
- Do not commit `WECHAT_APPID`, `WECHAT_SECRET`, access tokens, generated article drafts, or local `.env` files.
- Treat remote images in article content as a warning: WeChat drafts should use images uploaded through the content image endpoint.

## References

- Read `references/wechat-api.md` for endpoint facts and current permission notes.
- Read `references/article-workflow.md` for article creation and workspace flow.
- Read `references/formatting-policy.md` before manually changing generated HTML style.
- Read `references/safety-checks.md` before live draft, delete, or publish actions.

