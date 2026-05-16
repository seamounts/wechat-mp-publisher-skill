#!/usr/bin/env python3
"""WeChat Official Account helper CLI with JSON output."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import time
import uuid
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


API_BASE = "https://api.weixin.qq.com"
SCHEMA_VERSION = "v1"


class AppError(Exception):
    def __init__(self, code: str, message: str, *, data: Any = None, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data
        self.retryable = retryable


def emit(success: bool, code: str, message: str, *, data: Any = None, error: str = "", retryable: bool = False) -> None:
    payload: dict[str, Any] = {
        "success": success,
        "code": code,
        "message": message,
        "schema_version": SCHEMA_VERSION,
        "status": "completed" if success else "failed",
        "retryable": retryable,
    }
    if data is not None:
        payload["data"] = data
    if error:
        payload["error"] = error
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def mask(value: str) -> str:
    if not value:
        return ""
    if len(value) <= 8:
        return "***"
    return value[:4] + "***" + value[-4:]


def load_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AppError("CONFIG_INVALID", f"invalid JSON config: {path}: {exc}") from exc


def config_paths() -> list[Path]:
    paths: list[Path] = []
    if os.environ.get("WECHAT_MP_CONFIG"):
        paths.append(Path(os.environ["WECHAT_MP_CONFIG"]).expanduser())

    seen: set[Path] = set()
    for parent in [Path.cwd(), *Path.cwd().parents]:
        candidate = parent / "wechat-mp-publisher.json"
        if candidate not in seen:
            paths.append(candidate)
            seen.add(candidate)

    paths.append(Path.home() / ".config" / "wechat-mp-publisher" / "config.json")
    return paths


def load_config() -> dict[str, str]:
    merged: dict[str, Any] = {}
    used = ""
    for path in config_paths():
        if path.exists():
            merged.update(load_json_file(path))
            used = str(path)
            break

    wechat = merged.get("wechat", {}) if isinstance(merged.get("wechat", {}), dict) else {}
    appid = (
        os.environ.get("WECHAT_APPID")
        or os.environ.get("WECHAT_MP_APPID")
        or wechat.get("appid")
        or merged.get("wechat_appid")
        or ""
    )
    secret = (
        os.environ.get("WECHAT_SECRET")
        or os.environ.get("WECHAT_MP_SECRET")
        or wechat.get("secret")
        or merged.get("wechat_secret")
        or ""
    )
    return {"appid": str(appid), "secret": str(secret), "config_file": used}


def require_config() -> dict[str, str]:
    cfg = load_config()
    missing = [name for name in ("appid", "secret") if not cfg[name]]
    if missing:
        raise AppError(
            "CONFIG_MISSING",
            "missing WeChat credentials: " + ", ".join(missing),
            data={"missing": missing, "config_file": cfg["config_file"]},
        )
    return cfg


def cache_path() -> Path:
    explicit = os.environ.get("WECHAT_MP_TOKEN_CACHE")
    if explicit:
        return Path(explicit).expanduser()
    return Path.home() / ".cache" / "wechat-mp-publisher" / "access_token.json"


def read_token_cache(appid: str) -> dict[str, Any] | None:
    path = cache_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if data.get("appid") != appid:
        return None
    if float(data.get("expires_at", 0)) <= time.time() + 60:
        return None
    return data


def write_token_cache(appid: str, token: str, expires_in: int) -> None:
    path = cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "appid": appid,
        "access_token": token,
        "expires_at": time.time() + max(expires_in - 300, 60),
        "fetched_at": time.time(),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        path.chmod(0o600)
    except OSError:
        pass


def request_json(method: str, url: str, payload: Any = None, headers: dict[str, str] | None = None) -> dict[str, Any]:
    body = None
    final_headers = {"User-Agent": "wechat-mp-publisher-skill/0.1"}
    if headers:
        final_headers.update(headers)
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        final_headers["Content-Type"] = "application/json; charset=utf-8"
    req = urllib.request.Request(url, data=body, headers=final_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        raise AppError("HTTP_ERROR", f"HTTP {exc.code}: {raw}", retryable=500 <= exc.code < 600) from exc
    except urllib.error.URLError as exc:
        raise AppError("NETWORK_ERROR", str(exc), retryable=True) from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError("RESPONSE_INVALID", f"invalid JSON response: {raw[:300]}") from exc
    check_wechat_error(data)
    return data


def check_wechat_error(data: dict[str, Any]) -> None:
    errcode = data.get("errcode")
    if errcode in (None, 0):
        return
    raise AppError(
        "WECHAT_API_ERROR",
        f"WeChat API error {errcode}: {data.get('errmsg', '')}",
        data={"errcode": errcode, "errmsg": data.get("errmsg", "")},
        retryable=errcode in (-1, 45009),
    )


def get_access_token(force: bool = False) -> tuple[str, dict[str, Any]]:
    cfg = require_config()
    if not force:
        cached = read_token_cache(cfg["appid"])
        if cached:
            return str(cached["access_token"]), {
                "source": "cache",
                "appid": mask(cfg["appid"]),
                "expires_at": cached["expires_at"],
            }

    query = urllib.parse.urlencode(
        {
            "grant_type": "client_credential",
            "appid": cfg["appid"],
            "secret": cfg["secret"],
        }
    )
    data = request_json("GET", f"{API_BASE}/cgi-bin/token?{query}")
    token = str(data.get("access_token", ""))
    expires_in = int(data.get("expires_in", 0))
    if not token:
        raise AppError("TOKEN_MISSING", "token response did not include access_token", data=data)
    write_token_cache(cfg["appid"], token, expires_in)
    return token, {"source": "network", "appid": mask(cfg["appid"]), "expires_in": expires_in}


def token_url(path: str, token: str, params: dict[str, Any] | None = None) -> str:
    values = {"access_token": token}
    if params:
        values.update(params)
    return f"{API_BASE}{path}?{urllib.parse.urlencode(values)}"


def request_multipart(url: str, file_path: Path) -> dict[str, Any]:
    if not file_path.exists() or not file_path.is_file():
        raise AppError("FILE_NOT_FOUND", f"file not found: {file_path}")
    boundary = "----wechat-mp-" + uuid.uuid4().hex
    content_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
    filename = file_path.name
    head = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="media"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode("utf-8")
    tail = f"\r\n--{boundary}--\r\n".encode("utf-8")
    data = head + file_path.read_bytes() + tail
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "wechat-mp-publisher-skill/0.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        raise AppError("HTTP_ERROR", f"HTTP {exc.code}: {raw}", retryable=500 <= exc.code < 600) from exc
    except urllib.error.URLError as exc:
        raise AppError("NETWORK_ERROR", str(exc), retryable=True) from exc
    data = json.loads(raw)
    check_wechat_error(data)
    return data


def validate_draft_payload(payload: dict[str, Any], *, allow_missing_cover: bool = False) -> list[dict[str, str]]:
    warnings: list[dict[str, str]] = []
    articles = payload.get("articles")
    if not isinstance(articles, list) or not articles:
        raise AppError("DRAFT_INVALID", "draft payload must contain non-empty articles array")
    for index, article in enumerate(articles):
        if not isinstance(article, dict):
            raise AppError("DRAFT_INVALID", f"article {index} is not an object")
        title = str(article.get("title", "")).strip()
        content = str(article.get("content", "")).strip()
        digest = str(article.get("digest", "")).strip()
        author = str(article.get("author", "")).strip()
        cover = str(article.get("thumb_media_id", "")).strip()
        if not title:
            raise AppError("DRAFT_INVALID", f"article {index} missing title")
        if len(title) > 64:
            raise AppError("DRAFT_INVALID", f"article {index} title exceeds 64 characters")
        if author and len(author) > 16:
            warnings.append({"level": "warning", "message": f"article {index} author exceeds 16 characters"})
        if digest and len(digest) > 120:
            raise AppError("DRAFT_INVALID", f"article {index} digest exceeds 120 characters")
        if not content:
            raise AppError("DRAFT_INVALID", f"article {index} missing content")
        if len(content.encode("utf-8")) > 1024 * 1024:
            raise AppError("DRAFT_INVALID", f"article {index} content exceeds 1MB")
        if not cover and not allow_missing_cover:
            warnings.append({"level": "warning", "message": f"article {index} missing thumb_media_id"})
    return warnings


def cmd_config_check(args: argparse.Namespace) -> None:
    cfg = load_config()
    missing = [name for name in ("appid", "secret") if not cfg[name]]
    data = {
        "configured": not missing,
        "missing": missing,
        "appid": mask(cfg["appid"]),
        "secret": mask(cfg["secret"]),
        "config_file": cfg["config_file"],
    }
    if args.token_check:
        token, meta = get_access_token(force=args.force)
        data["token"] = {"access_token": mask(token), **meta}
    if missing:
        raise AppError("CONFIG_MISSING", "missing WeChat credentials: " + ", ".join(missing), data=data)
    emit(True, "CONFIG_OK", "configuration ready", data=data)


def cmd_token(args: argparse.Namespace) -> None:
    token, meta = get_access_token(force=args.force)
    data = {"access_token": token if args.raw else mask(token), **meta}
    emit(True, "TOKEN_READY", "access token ready", data=data)


def cmd_upload_image(args: argparse.Namespace) -> None:
    file_path = Path(args.file).expanduser()
    if not file_path.exists():
        raise AppError("FILE_NOT_FOUND", f"file not found: {file_path}")
    data = {
        "file": str(file_path),
        "purpose": args.purpose,
        "size_bytes": file_path.stat().st_size,
    }
    if args.dry_run:
        emit(True, "UPLOAD_DRY_RUN", "upload dry-run passed", data=data)
        return
    token, _ = get_access_token(force=args.force_token)
    if args.purpose == "content":
        result = request_multipart(token_url("/cgi-bin/media/uploadimg", token), file_path)
    else:
        result = request_multipart(token_url("/cgi-bin/material/add_material", token, {"type": "image"}), file_path)
    emit(True, "IMAGE_UPLOADED", "image uploaded", data={**data, "result": result})


def read_payload(path: str) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise AppError("FILE_NOT_FOUND", f"file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise AppError("JSON_INVALID", f"invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise AppError("JSON_INVALID", "payload must be a JSON object")
    return data


def cmd_draft_add(args: argparse.Namespace) -> None:
    payload = read_payload(args.file)
    warnings = validate_draft_payload(payload, allow_missing_cover=args.allow_missing_cover)
    if args.dry_run:
        emit(True, "DRAFT_DRY_RUN", "draft payload validated", data={"file": args.file, "warnings": warnings, "payload": payload})
        return
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/draft/add", token), payload)
    emit(True, "DRAFT_CREATED", "draft created", data={"file": args.file, "warnings": warnings, "result": result})


def cmd_draft_list(args: argparse.Namespace) -> None:
    token, _ = get_access_token(force=args.force_token)
    payload = {"offset": args.offset, "count": args.count, "no_content": int(args.no_content)}
    result = request_json("POST", token_url("/cgi-bin/draft/batchget", token), payload)
    emit(True, "DRAFT_LIST", "draft list fetched", data={"request": payload, "result": result})


def cmd_draft_get(args: argparse.Namespace) -> None:
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/draft/get", token), {"media_id": args.media_id})
    emit(True, "DRAFT_FETCHED", "draft fetched", data={"media_id": mask(args.media_id), "result": result})


def cmd_draft_delete(args: argparse.Namespace) -> None:
    if not args.confirm:
        raise AppError("CONFIRM_REQUIRED", "draft-delete requires --confirm")
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/draft/delete", token), {"media_id": args.media_id})
    emit(True, "DRAFT_DELETED", "draft deleted", data={"media_id": mask(args.media_id), "result": result})


def cmd_draft_update(args: argparse.Namespace) -> None:
    article = read_payload(args.article_json)
    payload = {"media_id": args.media_id, "index": args.index, "articles": article}
    if args.dry_run:
        emit(True, "DRAFT_UPDATE_DRY_RUN", "draft update dry-run prepared", data={"payload": payload})
        return
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/draft/update", token), payload)
    emit(True, "DRAFT_UPDATED", "draft updated", data={"media_id": mask(args.media_id), "result": result})


def cmd_publish_submit(args: argparse.Namespace) -> None:
    if not args.confirm:
        raise AppError("CONFIRM_REQUIRED", "publish-submit requires --confirm")
    payload: dict[str, Any] = {"media_id": args.media_id}
    if args.send_publish_date:
        payload["send_publish_date"] = args.send_publish_date
    if args.dry_run:
        emit(True, "PUBLISH_DRY_RUN", "publish submit dry-run prepared", data={"payload": {"media_id": mask(args.media_id), **({"send_publish_date": args.send_publish_date} if args.send_publish_date else {})}})
        return
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/freepublish/submit", token), payload)
    emit(True, "PUBLISH_SUBMITTED", "publish submitted", data={"media_id": mask(args.media_id), "result": result})


def cmd_publish_status(args: argparse.Namespace) -> None:
    token, _ = get_access_token(force=args.force_token)
    result = request_json("POST", token_url("/cgi-bin/freepublish/get", token), {"publish_id": args.publish_id})
    emit(True, "PUBLISH_STATUS", "publish status fetched", data={"publish_id": args.publish_id, "result": result})


def cmd_published_list(args: argparse.Namespace) -> None:
    token, _ = get_access_token(force=args.force_token)
    payload = {"offset": args.offset, "count": args.count, "no_content": int(args.no_content)}
    result = request_json("POST", token_url("/cgi-bin/freepublish/batchget", token), payload)
    emit(True, "PUBLISHED_LIST", "published list fetched", data={"request": payload, "result": result})


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="WeChat Official Account API helper")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("config-check")
    p.add_argument("--token-check", action="store_true")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_config_check)

    p = sub.add_parser("token")
    p.add_argument("--force", action="store_true")
    p.add_argument("--raw", action="store_true")
    p.set_defaults(func=cmd_token)

    p = sub.add_parser("upload-image")
    p.add_argument("file")
    p.add_argument("--purpose", choices=["content", "cover"], required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_upload_image)

    p = sub.add_parser("draft-add")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--allow-missing-cover", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_draft_add)

    p = sub.add_parser("draft-list")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--no-content", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_draft_list)

    p = sub.add_parser("draft-get")
    p.add_argument("media_id")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_draft_get)

    p = sub.add_parser("draft-delete")
    p.add_argument("media_id")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_draft_delete)

    p = sub.add_parser("draft-update")
    p.add_argument("media_id")
    p.add_argument("--index", type=int, default=0)
    p.add_argument("--article-json", required=True)
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_draft_update)

    p = sub.add_parser("publish-submit")
    p.add_argument("media_id")
    p.add_argument("--confirm", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--send-publish-date", default="")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_publish_submit)

    p = sub.add_parser("publish-status")
    p.add_argument("publish_id")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_publish_status)

    p = sub.add_parser("published-list")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--count", type=int, default=20)
    p.add_argument("--no-content", action="store_true")
    p.add_argument("--force-token", action="store_true")
    p.set_defaults(func=cmd_published_list)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
        return 0
    except AppError as exc:
        emit(False, exc.code, exc.message, data=exc.data, error=exc.message, retryable=exc.retryable)
        return 1


if __name__ == "__main__":
    sys.exit(main())
