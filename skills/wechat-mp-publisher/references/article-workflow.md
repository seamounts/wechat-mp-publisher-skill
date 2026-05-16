# Article Workflow

## Creation

For a new article, collect:

- topic
- reader
- article goal
- desired action after reading
- author
- title candidates
- digest
- cover image direction

Then create the local workspace:

```bash
python3 scripts/article_workspace.py init slug --title "标题" --author "作者"
```

## Draft Readiness

Before creating a draft:

1. Title exists and is not too long.
2. Digest is short and concrete.
3. Cover image has been uploaded as permanent material and has a `media_id`.
4. Content images are local or already converted to WeChat image URLs.
5. Preview HTML is checked when the article has non-trivial formatting.

## Publish Readiness

Before publishing:

1. Fetch or list the target draft.
2. Summarize title, digest, media ID, and any warnings.
3. Ask for explicit confirmation.
4. Submit publish.
5. Query status and report `publish_id`.

