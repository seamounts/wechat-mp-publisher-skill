#!/usr/bin/env python3
"""Validate a local WeChat article before draft or publish workflows."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import article_workspace


def emit(success: bool, code: str, message: str, *, data: Any = None, error: str = "") -> None:
    payload: dict[str, Any] = {
        "success": success,
        "code": code,
        "message": message,
        "schema_version": "v1",
        "status": "completed" if success else "failed",
        "retryable": False,
    }
    if data is not None:
        payload["data"] = data
    if error:
        payload["error"] = error
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def image_checks(article_path: Path, body: str) -> list[dict[str, str]]:
    checks: list[dict[str, str]] = []
    for image in article_workspace.find_markdown_images(body):
        src = image["src"].strip()
        if re.match(r"^https?://", src):
            checks.append({"level": "warning", "code": "REMOTE_IMAGE", "message": f"remote image should be uploaded to WeChat first: {src}"})
            continue
        resolved = (article_path.parent / src).resolve()
        if not resolved.exists():
            checks.append({"level": "error", "code": "IMAGE_NOT_FOUND", "message": f"image file not found: {src}"})
    return checks


def validate(args: argparse.Namespace) -> int:
    article_path = Path(args.article).expanduser()
    meta, body = article_workspace.read_article(article_path)
    resolved = article_workspace.resolve_metadata(meta, body)
    checks: list[dict[str, str]] = []

    title = resolved["title"].strip()
    author = resolved["author"].strip()
    digest = resolved["digest"].strip()

    if not title:
        checks.append({"level": "error", "code": "TITLE_MISSING", "message": "title is required"})
    elif len(title) > 64:
        checks.append({"level": "error", "code": "TITLE_TOO_LONG", "message": "title exceeds 64 characters"})

    if author and len(author) > 16:
        checks.append({"level": "warning", "code": "AUTHOR_LONG", "message": "author exceeds 16 characters"})

    if digest and len(digest) > 120:
        checks.append({"level": "error", "code": "DIGEST_TOO_LONG", "message": "digest exceeds 120 characters"})
    if args.target == "draft" and not args.cover_media_id:
        checks.append({"level": "warning", "code": "COVER_MEDIA_ID_MISSING", "message": "draft creation needs a permanent cover media_id"})

    checks.extend(image_checks(article_path, body))
    error_count = sum(1 for item in checks if item["level"] == "error")
    warning_count = sum(1 for item in checks if item["level"] == "warning")
    data = {
        "article": str(article_path),
        "target": args.target,
        "metadata": resolved,
        "checks": checks,
        "error_count": error_count,
        "warning_count": warning_count,
    }
    if error_count:
        emit(False, "ARTICLE_INVALID", "article has validation errors", data=data, error="article has validation errors")
        return 2
    emit(True, "ARTICLE_VALID", "article validation passed", data=data)
    if args.strict and warning_count:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate WeChat article markdown")
    parser.add_argument("article")
    parser.add_argument("--target", choices=["draft", "publish", "preview"], default="draft")
    parser.add_argument("--cover-media-id", default="")
    parser.add_argument("--strict", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        return validate(args)
    except article_workspace.AppError as exc:
        emit(False, exc.code, exc.message, error=exc.message)
        return 1


if __name__ == "__main__":
    sys.exit(main())

