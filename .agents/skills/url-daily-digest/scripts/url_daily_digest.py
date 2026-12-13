#!/usr/bin/env python3
"""Pull queued URL events, render a daily HTML digest, and ack processed messages.

The command is intentionally stdlib-only so Devin Automations can run it from a
fresh repository checkout without installing dependencies.
"""

from __future__ import annotations

import argparse
import html
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

API_BASE_URL = "https://api.cloudflare.com/client/v4"
EVENT_TYPE = "url.research.requested"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 url-daily-digest/0.1"
)
MAX_FETCH_BYTES = 1024 * 1024
MAX_TEXT_CHARS = 16000
JST = timezone(timedelta(hours=9))


def parse_meta_refresh(content: str) -> str:
    delay, separator, target = content.partition(";")
    if not separator:
        return ""
    delay = delay.lstrip()
    if not delay:
        return ""
    if not delay[0].isdigit() and not (len(delay) > 1 and delay[0] == "." and delay[1].isdigit()):
        return ""
    target = target.lstrip()
    if not target.lower().startswith("url"):
        return ""
    target = target[3:].lstrip()
    if not target.startswith("="):
        return ""
    return target[1:].lstrip().strip("'\"")


class PageExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.meta_title = ""
        self.meta_description = ""
        self.refresh_url = ""
        self._in_title = False
        self._skip_depth = 0
        self._template_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attr = {k.lower(): (v or "") for k, v in attrs}
        if tag in {"script", "style", "noscript", "svg", "template"}:
            self._skip_depth += 1
            if tag == "template":
                self._template_depth += 1
            return
        if tag == "title":
            self._in_title = True
            return
        if tag == "meta":
            if self._template_depth:
                return
            key = (attr.get("name") or attr.get("property") or "").lower()
            content = attr.get("content", "").strip()
            if content and key in {"og:title", "twitter:title"} and not self.meta_title:
                self.meta_title = content
            if content and key in {"description", "og:description", "twitter:description"} and not self.meta_description:
                self.meta_description = content
            if content and attr.get("http-equiv", "").lower() == "refresh":
                refresh_url = parse_meta_refresh(content)
                if refresh_url and not self.refresh_url:
                    self.refresh_url = refresh_url
            return
        if self._skip_depth:
            return
        if tag in {"h1", "h2", "h3", "p", "li", "blockquote", "br", "section", "article"}:
            self.text_parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in {"script", "style", "noscript", "svg", "template"} and self._skip_depth:
            self._skip_depth -= 1
            if tag == "template" and self._template_depth:
                self._template_depth -= 1
            return
        if tag == "title":
            self._in_title = False
            return
        if self._skip_depth:
            return
        if tag in {"h1", "h2", "h3", "p", "li", "blockquote", "section", "article"}:
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._skip_depth or self._in_title:
            return
        self.text_parts.append(data)

    @staticmethod
    def normalize(text: str) -> str:
        lines = []
        for line in text.splitlines():
            normalized = re.sub(r"\s+", " ", line).strip()
            if normalized:
                lines.append(normalized)
        return "\n".join(lines)

    @property
    def title(self) -> str:
        return self.meta_title or self.normalize(" ".join(self.title_parts)).replace("\n", " ")

    @property
    def text(self) -> str:
        return self.normalize("".join(self.text_parts))[:MAX_TEXT_CHARS]


def require_cloudflare_env() -> tuple[str, str]:
    account_id = os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account_id or not api_token:
        raise SystemExit("CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN are required")
    return account_id, api_token


def cloudflare_api(path: str, *, method: str = "GET", body: dict[str, Any] | None = None) -> Any:
    account_id, api_token = require_cloudflare_env()
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = urllib.request.Request(
        f"{API_BASE_URL}/accounts/{account_id}/{path.lstrip('/')}",
        data=payload,
        method=method,
        headers={
            "authorization": f"Bearer {api_token}",
            "content-type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", "replace")[:1000]
        raise RuntimeError(f"Cloudflare API failed: {error.code} {detail}") from error
    if data.get("success") is False:
        messages = "; ".join(str(e.get("message", e)) for e in data.get("errors") or [])
        raise RuntimeError(f"Cloudflare API failed: {messages or 'unknown error'}")
    return data.get("result")


def find_queue_id(name: str) -> str:
    result = cloudflare_api("queues?per_page=100")
    for queue in result or []:
        if queue.get("queue_name") == name or queue.get("name") == name:
            queue_id = queue.get("queue_id") or queue.get("id")
            if queue_id:
                return str(queue_id)
    raise RuntimeError(f"queue not found: {name}")


def parse_message_body(body: Any) -> dict[str, Any]:
    if isinstance(body, dict):
        return body
    if isinstance(body, str):
        try:
            parsed = json.loads(body)
            return parsed if isinstance(parsed, dict) else {"type": "unparsed", "rawBody": body}
        except json.JSONDecodeError:
            return {"type": "unparsed", "rawBody": body}
    return {"type": "unparsed", "rawBody": repr(body)}


class URLPolicyError(ValueError):
    pass


def validate_public_url(url: str) -> None:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError as error:
        raise URLPolicyError("URL is invalid") from error
    if parsed.scheme not in {"http", "https"}:
        raise URLPolicyError(f"unsupported URL scheme: {parsed.scheme or '(missing)'}")
    if not parsed.hostname:
        raise URLPolicyError("URL host is missing")
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError as error:
        raise URLPolicyError("URL port is invalid") from error
    try:
        addresses = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise URLPolicyError(f"URL host does not resolve: {parsed.hostname}") from error
    if not addresses:
        raise URLPolicyError(f"URL host does not resolve: {parsed.hostname}")
    for address in addresses:
        ip_text = str(address[4][0]).split("%", 1)[0]
        try:
            ip = ipaddress.ip_address(ip_text)
        except ValueError:
            continue
        if not ip.is_global:
            raise URLPolicyError(f"URL host resolves to a non-public address: {parsed.hostname}")


class PublicRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_public_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def public_url_opener() -> urllib.request.OpenerDirector:
    # Do not use ambient proxy settings: proxy resolution would bypass the
    # public-address check performed here.
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), PublicRedirectHandler())


def charset_from_html(raw: bytes) -> str:
    head = raw[:4096].decode("ascii", "ignore")
    patterns = [
        r"<meta\s+[^>]*charset\s*=\s*[\"' ]*([A-Za-z0-9._:-]+)",
        r"<meta\s+[^>]*content\s*=\s*[\"'][^\"']*charset=([A-Za-z0-9._:-]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, head, re.I)
        if match:
            return match.group(1)
    return ""


def decode_html(raw: bytes, content_type: str) -> tuple[str, str]:
    charset = ""
    match = re.search(r"charset=([^;\s]+)", content_type, re.I)
    if match:
        charset = match.group(1).strip('"')
    if not charset:
        charset = charset_from_html(raw)
    if charset:
        try:
            return raw.decode(charset, "replace"), charset
        except (LookupError, ValueError):
            pass
    return raw.decode("utf-8", "replace"), "utf-8"


def is_html_document(content_type: str, text_html: str) -> bool:
    if content_type:
        return "html" in content_type.lower()
    prefix = text_html.lstrip()[:200].lower()
    return prefix.startswith(("<!doctype html", "<html", "<head", "<meta"))


def reader_enabled() -> bool:
    return os.environ.get("URL_DIGEST_READER", "1") not in {"0", "false", "False", "no"}


def reader_target_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.username is not None or parsed.password is not None or parsed.query:
        return ""
    hostport = parsed.netloc.rsplit("@", 1)[-1]
    return urllib.parse.urlunsplit((parsed.scheme, hostport, parsed.path, "", ""))


def fetch_reader_text(url: str) -> dict[str, str]:
    target_url = reader_target_url(url)
    if not target_url:
        return {"error": "reader fallback skipped for URL credentials or query string", "reader_url": "", "title": "", "text": ""}
    reader_url = "https://r.jina.ai/" + target_url
    request = urllib.request.Request(
        reader_url,
        headers={
            "user-agent": USER_AGENT,
            "accept": "text/plain,text/markdown;q=0.9,*/*;q=0.5",
        },
    )
    try:
        validate_public_url(reader_url)
        with public_url_opener().open(request, timeout=30) as response:
            raw = response.read(MAX_FETCH_BYTES + 1)
    except Exception as error:
        return {"error": f"{type(error).__name__}: {error}", "reader_url": reader_url, "title": "", "text": ""}

    text = raw[:MAX_FETCH_BYTES].decode("utf-8", "replace")
    title = ""
    if text.startswith("Title: "):
        title = text.splitlines()[0].removeprefix("Title: ").strip()
    marker = "Markdown Content:\n\n"
    if marker in text:
        text = text.split(marker, 1)[1]
    return {
        "error": "",
        "reader_url": reader_url,
        "title": title,
        "text": PageExtractor.normalize(text)[:MAX_TEXT_CHARS],
    }


def should_use_reader(result: dict[str, Any]) -> bool:
    if not reader_enabled():
        return False
    if result.get("extraction") == "jina_reader":
        return False
    text = result.get("text") or ""
    return not result.get("ok") or len(text) < 500


def apply_reader_fallback(result: dict[str, Any], url: str, allow_reader: bool = True) -> dict[str, Any]:
    if allow_reader and should_use_reader(result):
        target_url = reader_target_url(result.get("final_url") or url)
        if not target_url:
            result["reader_error"] = "reader fallback skipped for URL credentials or query string"
            return result
        reader = fetch_reader_text(target_url)
        result["reader_url"] = reader.get("reader_url", "")
        result["reader_error"] = reader.get("error", "")
        if reader.get("text"):
            result["extraction"] = "jina_reader"
            result["title"] = reader.get("title") or result["title"]
            result["description"] = result["description"] or "\n".join((reader["text"].splitlines() or [""])[:2])[:500]
            result["text"] = reader["text"]
            result["truncated"] = len(reader["text"]) >= MAX_TEXT_CHARS
    return result


def fetch_page(url: str, _refresh_depth: int = 0) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        headers={
            "user-agent": USER_AGENT,
            "accept": "text/html,application/xhtml+xml,text/plain;q=0.8,*/*;q=0.5",
        },
    )
    try:
        validate_public_url(url)
        try:
            response = public_url_opener().open(request, timeout=20)
        except urllib.error.HTTPError as error:
            response = error
        with response:
            raw = response.read(MAX_FETCH_BYTES + 1)
            status = getattr(response, "status", response.getcode())
            final_url = response.geturl()
            validate_public_url(final_url)
            content_type = response.headers.get("content-type", "")
    except Exception as error:
        result = {
            "ok": False,
            "error": f"{type(error).__name__}: {error}",
            "status": None,
            "final_url": url,
            "content_type": "",
            "charset": "",
            "extraction": "direct",
            "reader_url": "",
            "reader_error": "",
            "title": "",
            "description": "",
            "text": "",
            "truncated": False,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        return apply_reader_fallback(result, url, allow_reader=not isinstance(error, URLPolicyError))

    text_html, charset = decode_html(raw[:MAX_FETCH_BYTES], content_type)
    extractor = PageExtractor()
    try:
        extractor.feed(text_html)
        extractor.close()
    except Exception:
        pass
    is_html = is_html_document(content_type, text_html)
    if (
        200 <= int(status or 0) < 300
        and is_html
        and extractor.refresh_url
        and len(extractor.text) < 500
        and _refresh_depth < 2
    ):
        try:
            refresh_target = urllib.parse.urljoin(final_url, extractor.refresh_url)
            validate_public_url(refresh_target)
        except ValueError:
            pass
        else:
            return fetch_page(refresh_target, _refresh_depth + 1)

    refresh_limit_reached = bool(
        200 <= int(status or 0) < 300
        and is_html
        and extractor.refresh_url
        and len(extractor.text) < 500
        and _refresh_depth >= 2
    )
    is_success = 200 <= int(status or 0) < 300 and not refresh_limit_reached
    result = {
        "ok": is_success,
        "error": "" if is_success else ("meta refresh limit reached" if refresh_limit_reached else f"HTTP {status}"),
        "status": status,
        "final_url": final_url,
        "content_type": content_type,
        "charset": charset,
        "title": extractor.title,
        "description": extractor.meta_description,
        "text": extractor.text,
        "extraction": "direct",
        "reader_url": "",
        "reader_error": "",
        "truncated": len(raw) > MAX_FETCH_BYTES or len(extractor.text) >= MAX_TEXT_CHARS,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
    return apply_reader_fallback(result, url)


def jst_date_string() -> str:
    return datetime.now(JST).date().isoformat()


def default_batch_path() -> Path:
    return Path("/tmp/url-daily-digest") / f"{jst_date_string()}-batch.json"


def write_json_private(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    path.chmod(0o600)


def load_json(path: str) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pull(args: argparse.Namespace) -> None:
    queue_id = args.queue_id or os.environ.get("QUEUE_ID") or find_queue_id(args.queue_name)
    result = cloudflare_api(
        f"queues/{queue_id}/messages/pull",
        method="POST",
        body={
            "batch_size": args.batch_size,
            "visibility_timeout_ms": args.visibility_timeout_ms,
        },
    )
    messages = result.get("messages", []) if isinstance(result, dict) else []
    items: list[dict[str, Any]] = []
    for message in messages:
        event = parse_message_body(message.get("body"))
        input_url = event.get("data", {}).get("url") if isinstance(event.get("data"), dict) else None
        valid = event.get("type") == EVENT_TYPE and isinstance(input_url, str) and input_url.startswith(("http://", "https://"))
        item: dict[str, Any] = {
            "message_id": message.get("id"),
            "lease_id": message.get("lease_id"),
            "event": event,
            "input_url": input_url or event.get("subject") or "",
            "note": event.get("data", {}).get("note") if isinstance(event.get("data"), dict) else None,
            "valid": valid,
            "error": "" if valid else "unsupported event type or missing data.url",
            "fetch": None,
        }
        if valid:
            item["fetch"] = fetch_page(input_url)
        items.append(item)

    out = Path(args.out) if args.out else default_batch_path()
    batch = {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "date_jst": jst_date_string(),
        "queue_id": queue_id,
        "queue_name": args.queue_name,
        "visibility_timeout_ms": args.visibility_timeout_ms,
        "items": items,
    }
    write_json_private(out, batch)
    print(json.dumps({"pulled": len(items), "batch": str(out)}, ensure_ascii=False))


def summary_for(item: dict[str, Any], summaries: dict[str, Any]) -> dict[str, Any]:
    items = summaries.get("items", {}) if isinstance(summaries, dict) else {}
    event = item.get("event") or {}
    return (
        items.get(str(item.get("message_id")))
        or items.get(str(event.get("id")))
        or items.get(str(item.get("input_url")))
        or {}
    )


def compact_digest_item(item: dict[str, Any]) -> dict[str, Any]:
    copied = dict(item)
    if copied.get("fetch"):
        fetch = dict(copied["fetch"])
        fetch.pop("text", None)
        copied["fetch"] = fetch
    return copied


def build_state(batch: dict[str, Any], summaries: dict[str, Any]) -> dict[str, Any]:
    items = []
    for item in batch.get("items") or []:
        copied = compact_digest_item(item)
        copied["summary"] = summary_for(item, summaries)
        items.append(copied)
    return {
        "version": 1,
        "date_jst": batch.get("date_jst") or jst_date_string(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "queue_id": batch.get("queue_id"),
        "queue_name": batch.get("queue_name"),
        "items": dedupe_items(items),
    }


def extract_state(path: str) -> dict[str, Any]:
    text = Path(path).read_text(encoding="utf-8")
    match = re.search(
        r'<script type="application/json" id="url-digest-data">(.*?)</script>',
        text,
        re.S,
    )
    if not match:
        raise RuntimeError(f"embedded digest state was not found in {path}")
    return json.loads(match.group(1))


def state_key(item: dict[str, Any]) -> str:
    event = item.get("event") or {}
    if item.get("message_id"):
        return f"message:{item['message_id']}"
    if event.get("id"):
        return f"event:{event['id']}"
    return f"url:{item.get('input_url', '')}#{event.get('time', '')}"


def canonical_url(url: str) -> str:
    try:
        parsed = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return url
    scheme = parsed.scheme.lower()
    host = parsed.hostname.lower()
    try:
        port = parsed.port
    except ValueError:
        port = None
    default_port = 443 if scheme == "https" else 80
    netloc = host if port in {None, default_port} else f"{host}:{port}"
    if parsed.username or parsed.password:
        userinfo = parsed.username or ""
        if parsed.password:
            userinfo += f":{parsed.password}"
        netloc = f"{userinfo}@{netloc}"
    path = parsed.path or "/"
    return urllib.parse.urlunsplit((scheme, netloc, path, parsed.query, ""))


def dedupe_key(item: dict[str, Any]) -> str:
    fetch = item.get("fetch") or {}
    url = fetch.get("final_url") or item.get("input_url") or ""
    if not url:
        return ""
    return canonical_url(url)


def has_summary(item: dict[str, Any]) -> bool:
    summary = item.get("summary") or {}
    return bool(summary.get("title") or summary.get("summary"))


def duplicate_key(duplicate: dict[str, Any]) -> str:
    if duplicate.get("message_id"):
        return f"message:{duplicate['message_id']}"
    if duplicate.get("event_id"):
        return f"event:{duplicate['event_id']}"
    return f"url:{duplicate.get('input_url', '')}#{duplicate.get('time', '')}"


def duplicate_entry(item: dict[str, Any]) -> dict[str, Any]:
    event = item.get("event") or {}
    return {
        "message_id": item.get("message_id"),
        "event_id": event.get("id"),
        "input_url": item.get("input_url") or "",
        "note": item.get("note"),
        "time": event.get("time"),
    }


def union_duplicates(*groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for group in groups:
        for duplicate in group or []:
            key = duplicate_key(duplicate)
            if key in seen:
                continue
            seen.add(key)
            merged.append(duplicate)
    return merged


def merge_duplicate(target: dict[str, Any], duplicate: dict[str, Any]) -> None:
    target["duplicates"] = union_duplicates(
        target.get("duplicates") or [],
        [duplicate_entry(duplicate)],
        duplicate.get("duplicates") or [],
    )
    if not has_summary(target) and has_summary(duplicate):
        target["summary"] = duplicate.get("summary")


def dedupe_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    positions: dict[str, int] = {}
    for item in items:
        key = dedupe_key(item)
        if key and key in positions:
            merge_duplicate(merged[positions[key]], item)
            continue
        if key:
            positions[key] = len(merged)
        merged.append(item)
    return merged


def all_state_keys(items: list[dict[str, Any]]) -> set[str]:
    keys = set()
    for item in items:
        keys.add(state_key(item))
        for duplicate in item.get("duplicates") or []:
            keys.add(duplicate_key(duplicate))
    return keys


def merge_states(existing: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    if existing.get("date_jst") != new.get("date_jst"):
        raise RuntimeError(
            f"cannot merge different digest dates: {existing.get('date_jst')} and {new.get('date_jst')}"
        )
    merged_items: list[dict[str, Any]] = []
    positions: dict[str, int] = {}
    for item in (existing.get("items") or []) + (new.get("items") or []):
        item = compact_digest_item(item)
        key = state_key(item)
        if key in positions:
            previous = merged_items[positions[key]]
            carried = union_duplicates(previous.get("duplicates") or [], item.get("duplicates") or [])
            if carried:
                item["duplicates"] = carried
            merged_items[positions[key]] = item
        else:
            positions[key] = len(merged_items)
            merged_items.append(item)
    merged = dict(new)
    merged["items"] = dedupe_items(merged_items)
    merged["merged_runs"] = int(existing.get("merged_runs") or 1) + 1
    return merged


def link_or_text(url: Any) -> str:
    text = str(url or "")
    escaped = html.escape(text)
    try:
        parsed = urllib.parse.urlsplit(text)
    except ValueError:
        return escaped
    if parsed.scheme in {"http", "https"} and parsed.hostname:
        return f'<a href="{html.escape(text, quote=True)}">{escaped}</a>'
    return escaped


def render_html(state: dict[str, Any]) -> str:
    date = state.get("date_jst") or jst_date_string()
    items = state.get("items") or []
    css = """
:root { color-scheme: light dark; --fg: #17202a; --muted: #667085; --bg: #ffffff; --card: #f8fafc; --line: #d0d7de; --accent: #0969da; }
@media (prefers-color-scheme: dark) { :root { --fg: #e6edf3; --muted: #9da7b3; --bg: #0d1117; --card: #161b22; --line: #30363d; --accent: #6cb6ff; } }
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--fg); font-family: system-ui, -apple-system, "Segoe UI", sans-serif; line-height: 1.65; }
main { max-width: 880px; margin: 0 auto; padding: 32px 18px 64px; }
header { border-bottom: 1px solid var(--line); margin-bottom: 24px; padding-bottom: 18px; }
h1 { font-size: 1.7rem; margin: 0 0 8px; }
h2 { font-size: 1.25rem; margin: 0 0 8px; }
a { color: var(--accent); overflow-wrap: anywhere; }
.meta, .toc, footer { color: var(--muted); font-size: 0.92rem; }
.toc ol { margin-top: 6px; }
article { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 18px 20px; margin: 18px 0; }
.summary { white-space: pre-wrap; }
ul.points { padding-left: 1.3rem; }
.note { border-left: 3px solid var(--accent); padding-left: 10px; color: var(--muted); }
.prompt { margin-top: 12px; }
.prompt summary { color: var(--muted); cursor: pointer; }
.prompt pre { white-space: pre-wrap; overflow-wrap: anywhere; background: var(--bg); padding: 12px; border-radius: 8px; }
.error { color: #b42318; }
@media (prefers-color-scheme: dark) { .error { color: #ff9b8a; } }
"""
    parts = [
        "<!doctype html><html lang=\"ja\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
        f"<title>{html.escape(str(date))} URL digest</title><style>{css}</style></head><body><main>",
        f"<header><h1>{html.escape(str(date))} URL digest</h1>",
        f"<div class=\"meta\">generated at {html.escape(str(state.get('generated_at', '')))} / source queue: {html.escape(str(state.get('queue_name') or state.get('queue_id') or ''))}</div>",
        "</header>",
    ]
    if not items:
        parts.append("<p>今日分として取り出されたURLはありませんでした。</p>")
    else:
        toc = []
        for index, item in enumerate(items, 1):
            fetch = item.get("fetch") or {}
            summary = item.get("summary") or {}
            title = summary.get("title") or fetch.get("title") or item.get("input_url") or "(unknown URL)"
            toc.append(f'<li><a href="#item-{index}">{html.escape(str(title))}</a></li>')
        parts.append(f"<nav class=\"toc\"><strong>一覧 ({len(items)}件)</strong><ol>{''.join(toc)}</ol></nav>")
        for index, item in enumerate(items, 1):
            fetch = item.get("fetch") or {}
            event = item.get("event") or {}
            summary = item.get("summary") or {}
            title = summary.get("title") or fetch.get("title") or item.get("input_url") or "(unknown URL)"
            input_url = item.get("input_url") or ""
            final_url = fetch.get("final_url") or input_url
            summary_text = summary.get("summary") or fetch.get("description") or "下読みメモはまだありません。"
            points = summary.get("key_points") or []
            if isinstance(points, str):
                points = [points]
            parts.append(f'<article id="item-{index}"><h2>{html.escape(str(title))}</h2>')
            if input_url:
                parts.append(f"<p>{link_or_text(input_url)}</p>")
            meta = [
                f"受信時刻: {event.get('time', '(unknown)')}",
                f"取得時刻: {fetch.get('fetched_at', '(not fetched)')}",
                f"HTTP status: {fetch.get('status', '(unknown)')}",
            ]
            if fetch.get("content_type"):
                meta.append(f"content-type: {fetch.get('content_type')}")
            parts.append(f"<div class=\"meta\">{' / '.join(html.escape(str(x)) for x in meta)}</div>")
            if final_url and final_url != input_url:
                parts.append(f"<div class=\"meta\">final URL: {link_or_text(final_url)}</div>")
            duplicates = item.get("duplicates") or []
            if duplicates:
                dup_parts = []
                for duplicate in duplicates:
                    entry = link_or_text(duplicate.get("input_url") or "(unknown URL)")
                    if duplicate.get("note"):
                        entry += f" (note: {html.escape(str(duplicate['note']))})"
                    dup_parts.append(f"<li>{entry}</li>")
                parts.append(
                    f'<details class="duplicates"><summary>重複する入力 ({len(duplicates)}件)</summary><ul>{"".join(dup_parts)}</ul></details>'
                )
            if item.get("note"):
                parts.append(f"<p class=\"note\">note: {html.escape(str(item['note']))}</p>")
            if item.get("error"):
                parts.append(f"<p class=\"error\">queue message error: {html.escape(str(item['error']))}</p>")
            elif fetch.get("error"):
                parts.append(f"<p class=\"error\">fetch error: {html.escape(str(fetch['error']))}</p>")
            parts.append(f"<p class=\"summary\">{html.escape(str(summary_text))}</p>")
            if points:
                parts.append("<ul class=\"points\">" + "".join(f"<li>{html.escape(str(point))}</li>" for point in points) + "</ul>")
            prompt = summary.get("imozuru_prompt")
            if prompt:
                parts.append(f'<details class="prompt"><summary>imozuru用の深掘りプロンプト</summary><pre>{html.escape(str(prompt))}</pre></details>')
            parts.append("</article>")
    parts.append(f"<footer>Generated by the html-sandbox url-daily-digest skill. {len(items)} queued URL(s).</footer>")
    embedded_state = json.dumps(state, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    parts.append(f'<script type="application/json" id="url-digest-data">{embedded_state}</script>')
    parts.append("</main></body></html>\n")
    return "\n".join(parts)


def render(args: argparse.Namespace) -> None:
    batch = load_json(args.batch)
    summaries = load_json(args.summaries) if args.summaries else {"items": {}}
    state = build_state(batch, summaries)
    merged = False
    if args.merge_html:
        state = merge_states(extract_state(args.merge_html), state)
        merged = True
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html(state), encoding="utf-8")
    print(json.dumps({"output": str(output), "items": len(state.get("items") or []), "merged": merged}, ensure_ascii=False))


def gh_command(args: argparse.Namespace, subcommand: str, positional: list[str], extra: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    command = [args.gh, "issue", "artifact", subcommand, *positional]
    if extra:
        command.extend(extra)
    if args.repo:
        command.extend(["-R", args.repo])
    try:
        return subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "").strip()
        raise RuntimeError(f"gh issue artifact {subcommand} failed: {detail}") from error


def artifact_matches(args: argparse.Namespace, artifact_name: str) -> list[dict[str, Any]]:
    result = gh_command(
        args,
        "list",
        [args.issue],
        ["--type", "embedded_html", "--json", "number,name,url,updatedAt", "--limit", "200"],
    )
    artifacts = json.loads(result.stdout or "[]")
    return [artifact for artifact in artifacts if artifact.get("name") == artifact_name]


def publish(args: argparse.Namespace) -> None:
    batch = load_json(args.batch)
    summaries = load_json(args.summaries) if args.summaries else {"items": {}}
    state = build_state(batch, summaries)
    artifact_name = args.artifact_name or f"{state['date_jst']}-url-digest"
    matches = artifact_matches(args, artifact_name)
    if len(matches) > 1:
        numbers = ", ".join(str(artifact.get("number")) for artifact in matches)
        raise RuntimeError(f"multiple artifacts named {artifact_name} exist: {numbers}")

    action = "create"
    artifact: dict[str, Any] | None = matches[0] if matches else None
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)

    if artifact:
        action = "edit"
        with tempfile.TemporaryDirectory(prefix="url-digest-artifact-") as temp_dir:
            existing_path = Path(temp_dir) / "existing.html"
            gh_command(
                args,
                "download",
                [args.issue, str(artifact["number"])],
                ["--output", str(existing_path), "--clobber"],
            )
            state = merge_states(extract_state(str(existing_path)), state)

        upload: subprocess.CompletedProcess[str] | None = None
        for _attempt in range(3):
            output.write_text(render_html(state), encoding="utf-8")
            upload = gh_command(
                args,
                "edit",
                [args.issue, str(artifact["number"])],
                ["--body-file", str(output), "--name", artifact_name],
            )
            with tempfile.TemporaryDirectory(prefix="url-digest-verify-") as temp_dir:
                verify_path = Path(temp_dir) / "verify.html"
                gh_command(
                    args,
                    "download",
                    [args.issue, str(artifact["number"])],
                    ["--output", str(verify_path), "--clobber"],
                )
                current_state = extract_state(str(verify_path))
            expected_keys = all_state_keys(state.get("items") or [])
            current_keys = all_state_keys(current_state.get("items") or [])
            if expected_keys.issubset(current_keys):
                state = current_state
                break
            state = merge_states(current_state, state)
        else:
            raise RuntimeError(f"artifact {artifact_name} did not converge after 3 edit attempts")
    else:
        output.write_text(render_html(state), encoding="utf-8")
        upload = gh_command(
            args,
            "create",
            [args.issue, f"{output}#{artifact_name}"],
        )
        matches = artifact_matches(args, artifact_name)
        if len(matches) != 1:
            numbers = ", ".join(str(item.get("number")) for item in matches)
            raise RuntimeError(f"artifact create did not produce exactly one {artifact_name}: {numbers or 'none'}")
        artifact = matches[0]

    print(
        json.dumps(
            {
                "action": action,
                "artifact_name": artifact_name,
                "artifact_number": artifact.get("number") if artifact else None,
                "artifact_url": artifact.get("url") if artifact else None,
                "items": len(state.get("items") or []),
                "output": str(output),
                "gh_output": upload.stdout.strip() if upload else "",
            },
            ensure_ascii=False,
        )
    )


def item_ack_default(item: dict[str, Any]) -> bool:
    if not item.get("valid"):
        return False
    fetch = item.get("fetch") or {}
    status = fetch.get("status")
    return bool(
        fetch.get("ok")
        or (isinstance(status, int) and 400 <= status < 500)
        or (fetch.get("extraction") == "jina_reader" and fetch.get("text"))
    )


def ack(args: argparse.Namespace) -> None:
    batch = load_json(args.batch)
    summaries = load_json(args.summaries) if args.summaries else {"items": {}}
    acks = []
    retries = []
    decisions = []
    for item in batch.get("items") or []:
        lease_id = item.get("lease_id")
        if not lease_id:
            continue
        summary = summary_for(item, summaries)
        should_ack = summary.get("ack") if isinstance(summary.get("ack"), bool) else item_ack_default(item)
        if should_ack:
            acks.append({"lease_id": lease_id})
        else:
            retries.append({"lease_id": lease_id, "delay_seconds": args.retry_delay_seconds})
        decisions.append({"message_id": item.get("message_id"), "ack": should_ack})
    if args.dry_run:
        print(json.dumps({"acked": len(acks), "retried": len(retries), "decisions": decisions, "dry_run": True}, ensure_ascii=False))
        return
    cloudflare_api(
        f"queues/{batch['queue_id']}/messages/ack",
        method="POST",
        body={"acks": acks, "retries": retries},
    )
    print(json.dumps({"acked": len(acks), "retried": len(retries), "decisions": decisions}, ensure_ascii=False))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    pull_parser = subparsers.add_parser("pull", help="pull one batch and fetch each URL")
    pull_parser.add_argument("--queue-name", default=os.environ.get("QUEUE_NAME", "url-events"))
    pull_parser.add_argument("--queue-id", default="")
    pull_parser.add_argument("--batch-size", type=int, default=20)
    pull_parser.add_argument("--visibility-timeout-ms", type=int, default=1_800_000)
    pull_parser.add_argument("--out", default="")
    pull_parser.set_defaults(func=pull)

    render_parser = subparsers.add_parser("render", help="render batch JSON and summaries as HTML")
    render_parser.add_argument("--batch", required=True)
    render_parser.add_argument("--summaries", default="")
    render_parser.add_argument("--output", required=True)
    render_parser.add_argument("--merge-html", default="", help="existing digest HTML whose embedded entries are merged before rendering")
    render_parser.set_defaults(func=render)

    publish_parser = subparsers.add_parser("publish", help="merge, render, and upload the digest as a dated issue artifact")
    publish_parser.add_argument("--batch", required=True)
    publish_parser.add_argument("--summaries", default="")
    publish_parser.add_argument("--output", required=True)
    publish_parser.add_argument("--issue", required=True)
    publish_parser.add_argument("--artifact-name", default="")
    publish_parser.add_argument("--repo", default="podhmo/html-sandbox")
    publish_parser.add_argument("--gh", default=os.environ.get("GH_BIN", "gh"))
    publish_parser.set_defaults(func=publish)

    ack_parser = subparsers.add_parser("ack", help="ack represented messages after artifact upload")
    ack_parser.add_argument("--batch", required=True)
    ack_parser.add_argument("--summaries", default="")
    ack_parser.add_argument("--retry-delay-seconds", type=int, default=300)
    ack_parser.add_argument("--dry-run", action="store_true")
    ack_parser.set_defaults(func=ack)
    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
