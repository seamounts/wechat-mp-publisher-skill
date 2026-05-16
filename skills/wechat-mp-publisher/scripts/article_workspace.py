#!/usr/bin/env python3
"""Local article workspace and draft payload helpers."""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "v1"


def emit(success: bool, code: str, message: str, *, data: Any = None, error: str = "") -> None:
    payload: dict[str, Any] = {
        "success": success,
        "code": code,
        "message": message,
        "schema_version": SCHEMA_VERSION,
        "status": "completed" if success else "failed",
        "retryable": False,
    }
    if data is not None:
        payload["data"] = data
    if error:
        payload["error"] = error
    print(json.dumps(payload, ensure_ascii=False, indent=2))


class AppError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---\n"):
        return {}, text
    end = text.find("\n---", 4)
    if end < 0:
        return {}, text
    raw = text[4:end].strip()
    body = text[end + 4 :].lstrip("\n")
    meta: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        meta[key.strip()] = value.strip().strip('"').strip("'")
    return meta, body


def read_article(path: Path) -> tuple[dict[str, str], str]:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise AppError("FILE_NOT_FOUND", f"file not found: {path}") from exc
    return parse_frontmatter(text)


def first_heading(markdown: str) -> str:
    for line in markdown.splitlines():
        match = re.match(r"^#\s+(.+)$", line.strip())
        if match:
            return match.group(1).strip()
    return ""


def resolve_metadata(meta: dict[str, str], body: str) -> dict[str, str]:
    return {
        "title": meta.get("title") or first_heading(body) or "未命名文章",
        "author": meta.get("author", ""),
        "digest": meta.get("digest") or meta.get("summary") or meta.get("description") or "",
        "content_source_url": meta.get("content_source_url", ""),
    }


def render_inline(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"`([^`]+)`", r"<code style=\"background:#f6f7f8;padding:2px 4px;border-radius:4px;\">\1</code>", escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong style=\"font-weight:600;color:#1f2937;\">\1</strong>", escaped)
    escaped = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", escaped)
    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"<a href=\"\2\" style=\"color:#2563eb;text-decoration:none;\">\1</a>", escaped)
    return escaped


def paragraph(text: str) -> str:
    return f'<p style="margin:0 0 16px;color:#2f3742;font-size:16px;line-height:1.78;">{render_inline(text)}</p>'


def markdown_to_html(markdown: str) -> str:
    lines = markdown.splitlines()
    out: list[str] = [
        '<section style="max-width:677px;margin:0 auto;padding:8px 0;font-family:-apple-system,BlinkMacSystemFont,\'Segoe UI\',sans-serif;">'
    ]
    in_ul = False
    in_ol = False
    in_code = False
    code_lines: list[str] = []

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    for raw in lines:
        line = raw.rstrip()
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_code:
                out.append(
                    '<pre style="overflow:auto;background:#f6f7f8;border-radius:6px;padding:12px;margin:0 0 16px;line-height:1.6;">'
                    + html.escape("\n".join(code_lines))
                    + "</pre>"
                )
                code_lines = []
                in_code = False
            else:
                close_lists()
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not stripped:
            close_lists()
            continue
        image = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", stripped)
        if image:
            close_lists()
            alt, src = image.group(1), image.group(2)
            out.append(
                f'<p style="margin:20px 0;text-align:center;"><img src="{html.escape(src)}" alt="{html.escape(alt)}" style="max-width:100%;height:auto;border-radius:6px;" /></p>'
            )
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            close_lists()
            level = len(heading.group(1))
            text = render_inline(heading.group(2))
            if level == 1:
                out.append(f'<h1 style="font-size:24px;line-height:1.35;margin:0 0 22px;color:#111827;font-weight:700;">{text}</h1>')
            elif level == 2:
                out.append(f'<h2 style="font-size:20px;line-height:1.45;margin:28px 0 14px;color:#111827;font-weight:700;">{text}</h2>')
            else:
                out.append(f'<h3 style="font-size:17px;line-height:1.5;margin:22px 0 12px;color:#1f2937;font-weight:700;">{text}</h3>')
            continue
        if stripped.startswith(">"):
            close_lists()
            quote = stripped.lstrip(">").strip()
            out.append(
                '<blockquote style="margin:0 0 18px;padding:12px 14px;border-left:4px solid #94a3b8;background:#f8fafc;color:#334155;line-height:1.75;">'
                + render_inline(quote)
                + "</blockquote>"
            )
            continue
        bullet = re.match(r"^[-*]\s+(.+)$", stripped)
        if bullet:
            if not in_ul:
                close_lists()
                out.append('<ul style="margin:0 0 16px 1.2em;padding:0;color:#2f3742;font-size:16px;line-height:1.75;">')
                in_ul = True
            out.append(f"<li>{render_inline(bullet.group(1))}</li>")
            continue
        numbered = re.match(r"^\d+[.]\s+(.+)$", stripped)
        if numbered:
            if not in_ol:
                close_lists()
                out.append('<ol style="margin:0 0 16px 1.2em;padding:0;color:#2f3742;font-size:16px;line-height:1.75;">')
                in_ol = True
            out.append(f"<li>{render_inline(numbered.group(1))}</li>")
            continue
        close_lists()
        out.append(paragraph(stripped))
    close_lists()
    out.append("</section>")
    return "\n".join(out)


def find_markdown_images(markdown: str) -> list[dict[str, str]]:
    images: list[dict[str, str]] = []
    for match in re.finditer(r"!\[([^\]]*)\]\(([^)]+)\)", markdown):
        images.append({"alt": match.group(1), "src": match.group(2)})
    return images


def cmd_init(args: argparse.Namespace) -> None:
    root = Path(args.root).expanduser()
    target = root / "articles" / args.slug
    target.mkdir(parents=True, exist_ok=True)
    (target / "assets").mkdir(exist_ok=True)
    template_path = Path(__file__).resolve().parents[1] / "assets" / "article-template.md"
    content = template_path.read_text(encoding="utf-8")
    if args.title:
        content = content.replace('title: "文章标题"', f'title: "{args.title}"').replace("# 文章标题", f"# {args.title}")
    if args.author:
        content = content.replace('author: "作者"', f'author: "{args.author}"')
    article = target / "article.md"
    if article.exists() and not args.force:
        raise AppError("FILE_EXISTS", f"article already exists: {article}; use --force to overwrite")
    article.write_text(content, encoding="utf-8")
    emit(True, "WORKSPACE_CREATED", "article workspace created", data={"article": str(article), "assets": str(target / "assets")})


def cmd_inspect(args: argparse.Namespace) -> None:
    path = Path(args.article).expanduser()
    meta, body = read_article(path)
    resolved = resolve_metadata(meta, body)
    images = find_markdown_images(body)
    emit(True, "ARTICLE_INSPECTED", "article inspected", data={"article": str(path), "metadata": resolved, "images": images})


def cmd_build_draft(args: argparse.Namespace) -> None:
    path = Path(args.article).expanduser()
    meta, body = read_article(path)
    resolved = resolve_metadata(meta, body)
    if args.title:
        resolved["title"] = args.title
    if args.author:
        resolved["author"] = args.author
    if args.digest:
        resolved["digest"] = args.digest
    if args.content_source_url:
        resolved["content_source_url"] = args.content_source_url
    content = markdown_to_html(body)
    article = {
        "title": resolved["title"],
        "author": resolved["author"],
        "digest": resolved["digest"],
        "content": content,
        "content_source_url": resolved["content_source_url"],
        "thumb_media_id": args.cover_media_id,
        "show_cover_pic": 1 if args.cover_media_id and args.show_cover_pic else 0,
        "need_open_comment": 1 if args.open_comment else 0,
        "only_fans_can_comment": 1 if args.fans_only_comment else 0,
    }
    payload = {"articles": [article]}
    output = Path(args.output).expanduser() if args.output else None
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    emit(True, "DRAFT_PAYLOAD_READY", "draft payload ready", data={"output": str(output) if output else "", "payload": payload})


def cmd_preview(args: argparse.Namespace) -> None:
    path = Path(args.article).expanduser()
    meta, body = read_article(path)
    resolved = resolve_metadata(meta, body)
    content = markdown_to_html(body)
    page = (
        "<!doctype html><html><head><meta charset=\"utf-8\"><title>"
        + html.escape(resolved["title"])
        + "</title></head><body style=\"margin:0;padding:24px;background:#f3f4f6;\">"
        + content
        + "</body></html>"
    )
    output = Path(args.output).expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    emit(True, "PREVIEW_READY", "preview written", data={"output": str(output)})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local article workspace helper")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init")
    p.add_argument("slug")
    p.add_argument("--title", default="")
    p.add_argument("--author", default="")
    p.add_argument("--root", default=".")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("inspect")
    p.add_argument("article")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("build-draft")
    p.add_argument("article")
    p.add_argument("--cover-media-id", default="")
    p.add_argument("--output", default="")
    p.add_argument("--title", default="")
    p.add_argument("--author", default="")
    p.add_argument("--digest", default="")
    p.add_argument("--content-source-url", default="")
    p.add_argument("--show-cover-pic", action="store_true")
    p.add_argument("--open-comment", action="store_true")
    p.add_argument("--fans-only-comment", action="store_true")
    p.set_defaults(func=cmd_build_draft)

    p = sub.add_parser("preview")
    p.add_argument("article")
    p.add_argument("--output", required=True)
    p.set_defaults(func=cmd_preview)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
        return 0
    except AppError as exc:
        emit(False, exc.code, exc.message, error=exc.message)
        return 1


if __name__ == "__main__":
    sys.exit(main())

