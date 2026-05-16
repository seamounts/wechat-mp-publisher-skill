# Source Analysis

The implementation is inspired by `geekjourneyx/md2wechat-skill`, reviewed locally at commit `5a79fb0`.

Key lessons reused:

- Keep the skill body as an operating protocol.
- Put repeatable and risky operations in scripts with JSON output.
- Use a confirmation-first path: inspect, preview, draft, then publish.
- Separate normal article drafts from image-first posts.
- Validate configuration before remote WeChat operations.
- Never upload, create drafts, publish, or delete unless the user explicitly requests that action.

The new skill broadens the original idea from Markdown conversion into a fuller local article workflow: article creation, formatting, draft management, and publishing.

