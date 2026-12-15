#!/usr/bin/env python3
"""Pull queued URL events, render a daily HTML digest, and ack processed messages.

The command is intentionally stdlib-only so Devin Automations can run it from a
fresh repository checkout without installing dependencies.
"""

from __future__ import annotations

import argparse
import hashlib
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
import uuid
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
MAX_LINK_CANDIDATES = 100
MAX_FOLLOWUP_DEPTH = 2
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
        self.base_href = ""
        self.link_candidates: list[dict[str, Any]] = []
        self._open_links: list[dict[str, Any]] = []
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
        if tag == "base" and attr.get("href") and not self.base_href:
            self.base_href = attr["href"].strip()
            return
        if tag == "a" and attr.get("href"):
            link = {"href": attr["href"].strip(), "text_parts": []}
            if link["href"]:
                self.link_candidates.append(link)
                self._open_links.append(link)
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
        if tag == "a" and self._open_links:
            self._open_links.pop()
        if tag in {"h1", "h2", "h3", "p", "li", "blockquote", "section", "article"}:
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title_parts.append(data)
        if self._skip_depth or self._in_title:
            return
        self.text_parts.append(data)
        for link in self._open_links:
            link["text_parts"].append(data)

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

    def links(self, base_url: str) -> list[dict[str, str]]:
        links: list[dict[str, str]] = []
        seen: set[str] = set()
        document_base_url = base_url
        if self.base_href:
            try:
                base_candidate = urllib.parse.urljoin(base_url, self.base_href)
                base_parts = urllib.parse.urlsplit(base_candidate)
                if base_parts.scheme in {"http", "https"} and base_parts.hostname:
                    document_base_url = base_candidate
            except ValueError:
                pass
        for candidate in self.link_candidates:
            try:
                absolute = urllib.parse.urljoin(document_base_url, candidate.get("href") or "")
                parsed = urllib.parse.urlsplit(absolute)
            except ValueError:
                continue
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                continue
            url = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))
            if url in seen:
                continue
            seen.add(url)
            text = self.normalize("".join(candidate.get("text_parts") or [])).replace("\n", " ")[:160]
            links.append({"url": url, "text": text})
            if len(links) >= MAX_LINK_CANDIDATES:
                break
        return links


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
            "links": [],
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
        "links": extractor.links(final_url),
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



def batch_paths(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(path) for path in value]
    return [str(value)]


def load_summaries(value: Any) -> dict[str, Any]:
    paths = [path for path in batch_paths(value) if path]
    merged: dict[str, Any] = {"items": {}}
    for path in paths:
        data = load_json(path)
        items = data.get("items") if isinstance(data, dict) else None
        if isinstance(items, dict):
            merged["items"].update(items)
    return merged


def load_batches(value: Any) -> dict[str, Any]:
    batches = [load_json(path) for path in batch_paths(value)]
    if not batches:
        raise RuntimeError("at least one batch is required")
    combined = dict(batches[0])
    combined["items"] = list(batches[0].get("items") or [])
    for batch in batches[1:]:
        if batch.get("date_jst") != combined.get("date_jst"):
            raise RuntimeError(f"cannot combine different digest dates: {combined.get('date_jst')} and {batch.get('date_jst')}")
        if batch.get("queue_id") != combined.get("queue_id"):
            raise RuntimeError("cannot combine batches from different queues")
        combined["items"].extend(batch.get("items") or [])
    combined["batch_count"] = len(batches)
    return combined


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
        fetch.pop("links", None)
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


SOURCE_ROLE_LABELS = {
    "primary": "一次情報",
    "reporting": "紹介記事",
    "review": "体験・レビュー",
    "analysis": "分析",
    "social": "ソーシャル",
    "unknown": "未分類",
}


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


def dedupe_merge_key(item: dict[str, Any]) -> str:
    key = dedupe_key(item)
    meta = followup_meta(item)
    if not key or not meta:
        return key
    parent_url_key = canonical_url(str(meta.get("parent_canonical_url") or meta.get("parent_url") or ""))
    parent_event_key = str(meta.get("parent_event_id") or "")
    parent_key = parent_event_key if followup_depth(meta) > 1 else (parent_url_key or parent_event_key)
    return f"{key}#followup:{parent_key}"


def merge_note_text(existing: Any, incoming: Any) -> Any:
    if not existing:
        return incoming
    if not incoming:
        return existing
    existing_text = str(existing)
    incoming_text = str(incoming)
    lines = existing_text.splitlines() or [existing_text]
    existing_lines = set(lines)
    for line in incoming_text.splitlines() or [incoming_text]:
        if line not in existing_lines:
            lines.append(line)
    return "\n".join(lines)


def dedupe_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    positions: dict[str, int] = {}
    for item in items:
        key = dedupe_merge_key(item)
        if key and key in positions:
            canonical = merged[positions[key]]
            if not has_summary(canonical) and has_summary(item):
                canonical["summary"] = item.get("summary")
            canonical["note"] = merge_note_text(canonical.get("note"), item.get("note"))
            continue
        if key:
            positions[key] = len(merged)
        merged.append(item)
    return merged


def followup_meta(item: dict[str, Any]) -> dict[str, Any]:
    event = item.get("event") or {}
    data = event.get("data") if isinstance(event.get("data"), dict) else {}
    meta = data.get("digest_followup") if isinstance(data, dict) else None
    return meta if isinstance(meta, dict) else {}


def followup_depth(meta: dict[str, Any]) -> int:
    try:
        return int(meta.get("depth") or 1)
    except (TypeError, ValueError):
        return 1


def resolve_followup_graph(items: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    by_event_id: dict[str, dict[str, Any]] = {}
    by_canonical_url: dict[str, dict[str, Any]] = {}
    for item in items:
        event = item.get("event") or {}
        if event.get("id"):
            by_event_id.setdefault(str(event["id"]), item)
        key = dedupe_key(item)
        if key:
            by_canonical_url.setdefault(key, item)

    parent_by_child: dict[str, str] = {}
    item_by_key = {state_key(item): item for item in items}
    for child in items:
        meta = followup_meta(child)
        if not meta:
            continue
        depth = followup_depth(meta)
        if depth < 1 or depth > MAX_FOLLOWUP_DEPTH:
            continue
        parent = None
        parent_event_id = meta.get("parent_event_id")
        if parent_event_id:
            parent = by_event_id.get(str(parent_event_id))
        if parent is None and meta.get("parent_canonical_url"):
            parent = by_canonical_url.get(canonical_url(str(meta["parent_canonical_url"])))
        if parent is None or parent is child:
            continue
        child_key = state_key(child)
        parent_key = state_key(parent)
        if child_key == parent_key or dedupe_key(child) == dedupe_key(parent):
            continue
        parent_by_child[child_key] = parent_key

    # Drop one edge from every cycle. Nested followups are rendered recursively,
    # so cyclic source links must remain independent entries instead.
    for child_key in list(parent_by_child):
        seen: set[str] = set()
        current = child_key
        cyclic = False
        while current in parent_by_child:
            if current in seen:
                cyclic = True
                break
            seen.add(current)
            current = parent_by_child[current]
        if cyclic:
            parent_by_child.pop(child_key, None)

    children_by_parent: dict[str, list[dict[str, Any]]] = {}
    roots: list[dict[str, Any]] = []
    for item in items:
        key = state_key(item)
        parent_key = parent_by_child.get(key)
        if parent_key and parent_key in item_by_key:
            children_by_parent.setdefault(parent_key, []).append(item)
        else:
            roots.append(item)
    for children in children_by_parent.values():
        children.sort(key=lambda child: (followup_depth(followup_meta(child)), str((child.get("event") or {}).get("time") or "")))
    return roots, children_by_parent


def resolve_digest_entries(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    roots, children_by_parent = resolve_followup_graph(items)

    def build_node(item: dict[str, Any], seen: set[str]) -> dict[str, Any]:
        key = state_key(item)
        node = dict(item)
        node.pop("followups", None)
        if key in seen:
            return node
        current_seen = seen | {key}
        child_nodes = []
        for child in children_by_parent.get(key, []):
            child_key = state_key(child)
            if child_key not in current_seen:
                child_nodes.append(build_node(child, current_seen))
        if child_nodes:
            node["followups"] = child_nodes
        return node

    def merge_sibling_nodes(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        positions: dict[str, int] = {}
        for node in nodes:
            key = dedupe_key(node)
            if key and key in positions:
                canonical = merged[positions[key]]
                if not has_summary(canonical) and has_summary(node):
                    canonical["summary"] = node.get("summary")
                canonical["note"] = merge_note_text(canonical.get("note"), node.get("note"))
                if not (canonical.get("fetch") or {}).get("ok") and (node.get("fetch") or {}).get("ok"):
                    canonical["fetch"] = node.get("fetch")
                combined_followups = list(canonical.get("followups") or []) + list(node.get("followups") or [])
                if combined_followups:
                    canonical["followups"] = combined_followups
                continue
            if key:
                positions[key] = len(merged)
            merged.append(node)
        for node in merged:
            if node.get("followups"):
                node["followups"] = merge_sibling_nodes(node["followups"])
        return merged

    return merge_sibling_nodes([build_node(item, set()) for item in roots])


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
            item["note"] = merge_note_text(previous.get("note"), item.get("note"))
            if not has_summary(item) and has_summary(previous):
                item["summary"] = previous.get("summary")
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


def valid_source_roles(summary: dict[str, Any]) -> list[str]:
    roles = summary.get("source_roles") or []
    if isinstance(roles, str):
        roles = [roles]
    return [str(role) for role in roles if str(role) in SOURCE_ROLE_LABELS]


def role_badges_html(summary: dict[str, Any]) -> str:
    roles = valid_source_roles(summary)
    if not roles:
        return ""
    return "".join(f' <span class="role">{html.escape(SOURCE_ROLE_LABELS[role])}</span>' for role in roles)


def followup_title(item: dict[str, Any]) -> str:
    fetch = item.get("fetch") or {}
    summary = item.get("summary") or {}
    return str(summary.get("title") or fetch.get("title") or item.get("input_url") or "(unknown URL)")


def render_imozuru_prompt_details(summary: dict[str, Any], item: dict[str, Any]) -> str:
    prompt = summary.get("imozuru_prompt")
    if not prompt:
        return ""
    parts = ['<details class="prompt"><summary>imozuru用の深掘りプロンプト</summary>']
    followups = item.get("followups") or []
    if followups:
        context_items = []
        for followup in followups:
            fetch = followup.get("fetch") or {}
            meta = followup_meta(followup)
            kind = "原典" if str(meta.get("kind") or "primary_source") == "primary_source" else "関連一次情報"
            url = fetch.get("final_url") or followup.get("input_url") or ""
            if url:
                fetch_note = ""
                if not fetch.get("ok"):
                    status = fetch.get("status")
                    detail = f"HTTP {status}" if status else str(fetch.get("error") or "fetch failed")
                    fetch_note = f' <span class="meta">(取得失敗: {html.escape(detail)})</span>'
                context_items.append(f"<li>{html.escape(kind)}URL: {link_or_text(url)}{fetch_note}</li>")
        if context_items:
            parts.append('<div class="prompt-context">補足情報:<ul>' + ''.join(context_items) + '</ul></div>')
    parts.append(f'<pre>{html.escape(str(prompt))}</pre></details>')
    return ''.join(parts)


def render_followup_block(item: dict[str, Any]) -> str:
    fetch = item.get("fetch") or {}
    summary = item.get("summary") or {}
    meta = followup_meta(item)
    title = followup_title(item)
    url = fetch.get("final_url") or item.get("input_url") or ""
    kind = str(meta.get("kind") or "primary_source")
    kind_label = "原典" if kind == "primary_source" else "関連一次情報"
    points = summary.get("key_points") or []
    if isinstance(points, str):
        points = [points]
    points = [str(point) for point in points]
    summary_text = str(summary.get("summary") or fetch.get("description") or "")
    lead = points[0] if points else summary_text

    parts = ['<section class="followup">']
    parts.append(f'<div class="meta">{html.escape(kind_label)}: <a href="{html.escape(str(url), quote=True)}">{html.escape(title)}</a></div>')
    if item.get("error"):
        parts.append(f'<p class="error">queue message error: {html.escape(str(item["error"]))}</p>')
    elif fetch.get("error"):
        parts.append(f'<p class="error">fetch error: {html.escape(str(fetch["error"]))}</p>')
    if lead:
        parts.append(f'<p class="followup-lead">{html.escape(kind_label)}からの追記: {html.escape(lead)}</p>')
    detail_parts = []
    if summary_text:
        detail_parts.append(f'<p class="summary">{html.escape(summary_text)}</p>')
    if points:
        detail_parts.append('<ul class="points">' + ''.join(f'<li>{html.escape(point)}</li>' for point in points) + '</ul>')
    prompt_details = render_imozuru_prompt_details(summary, item)
    if prompt_details:
        detail_parts.append(prompt_details)
    for nested in item.get("followups") or []:
        detail_parts.append(render_followup_block(nested))
    if detail_parts:
        parts.append(f'<details class="followup-details"><summary>{html.escape(kind_label)}の詳細</summary>{"".join(detail_parts)}</details>')
    parts.append('</section>')
    return ''.join(parts)


def render_html(state: dict[str, Any]) -> str:
    date = state.get("date_jst") or jst_date_string()
    items = state.get("items") or []
    entries = resolve_digest_entries(items)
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
.note { border-left: 3px solid var(--accent); padding-left: 10px; color: var(--muted); white-space: pre-wrap; }
.prompt { margin-top: 12px; }
.prompt summary { color: var(--muted); cursor: pointer; }
.prompt pre { white-space: pre-wrap; overflow-wrap: anywhere; background: var(--bg); padding: 12px; border-radius: 8px; }
.prompt-context { color: var(--muted); font-size: 0.92rem; margin: 8px 0; }
.prompt-context ul { margin: 4px 0 8px 18px; padding: 0; }
.role { display: inline-block; border: 1px solid var(--line); border-radius: 999px; color: var(--muted); font-size: 0.72rem; font-weight: 500; line-height: 1.4; margin-left: 0.35rem; padding: 0.1rem 0.5rem; vertical-align: middle; }
.followup { border-top: 1px solid var(--line); margin-top: 14px; padding-top: 12px; }
.followup-lead { margin-bottom: 6px; }
.followup-details summary { color: var(--muted); cursor: pointer; }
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
    if not entries:
        parts.append("<p>今日分として取り出されたURLはありませんでした。</p>")
    else:
        toc = []
        for index, item in enumerate(entries, 1):
            fetch = item.get("fetch") or {}
            summary = item.get("summary") or {}
            title = summary.get("title") or fetch.get("title") or item.get("input_url") or "(unknown URL)"
            toc.append(f'<li><a href="#item-{index}">{html.escape(str(title))}</a></li>')
        parts.append(f"<nav class=\"toc\"><strong>一覧 ({len(entries)}件)</strong><ol>{''.join(toc)}</ol></nav>")
        for index, item in enumerate(entries, 1):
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
            parts.append(f'<article id="item-{index}"><h2>{html.escape(str(title))}{role_badges_html(summary)}</h2>')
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
            followups = item.get("followups") or []
            if followups:
                first = followups[0]
                first_fetch = first.get("fetch") or {}
                first_url = first_fetch.get("final_url") or first.get("input_url") or ""
                first_meta = followup_meta(first)
                first_kind = "原典" if str(first_meta.get("kind") or "primary_source") == "primary_source" else "関連一次情報"
                parts.append(f'<div class="meta">{html.escape(first_kind)}: <a href="{html.escape(str(first_url), quote=True)}">{html.escape(followup_title(first))}</a></div>')
            if item.get("note"):
                parts.append(f"<p class=\"note\">note: {html.escape(str(item['note']))}</p>")
            if item.get("error"):
                parts.append(f"<p class=\"error\">queue message error: {html.escape(str(item['error']))}</p>")
            elif fetch.get("error"):
                parts.append(f"<p class=\"error\">fetch error: {html.escape(str(fetch['error']))}</p>")
            parts.append(f"<p class=\"summary\">{html.escape(str(summary_text))}</p>")
            if points:
                parts.append("<ul class=\"points\">" + "".join(f"<li>{html.escape(str(point))}</li>" for point in points) + "</ul>")
            for followup in followups:
                parts.append(render_followup_block(followup))
            prompt_details = render_imozuru_prompt_details(summary, item)
            if prompt_details:
                parts.append(prompt_details)
            parts.append("</article>")
    parts.append(f"<footer>Generated by the html-sandbox url-daily-digest skill. {len(items)} queued message(s), {len(entries)} rendered entries.</footer>")
    embedded_state = json.dumps(state, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    parts.append(f'<script type="application/json" id="url-digest-data">{embedded_state}</script>')
    parts.append("</main></body></html>\n")
    return "\n".join(parts)


def render(args: argparse.Namespace) -> None:
    batch = load_batches(args.batch)
    summaries = load_summaries(args.summaries)
    state = build_state(batch, summaries)
    merged = False
    if args.merge_html:
        state = merge_states(extract_state(args.merge_html), state)
        merged = True
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(render_html(state), encoding="utf-8")
    raw_count = len(state.get("items") or [])
    print(json.dumps({"output": str(output), "items": len(resolve_digest_entries(state.get("items") or [])), "raw_items": raw_count, "merged": merged}, ensure_ascii=False))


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
    batch = load_batches(args.batch)
    summaries = load_summaries(args.summaries)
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
            expected_keys = {state_key(item) for item in state.get("items") or []}
            current_keys = {state_key(item) for item in current_state.get("items") or []}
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
                "items": len(resolve_digest_entries(state.get("items") or [])),
                "raw_items": len(state.get("items") or []),
                "output": str(output),
                "gh_output": upload.stdout.strip() if upload else "",
            },
            ensure_ascii=False,
        )
    )


def followup_requests_for(summary: dict[str, Any]) -> list[dict[str, Any]]:
    requests = summary.get("followup_requests") or []
    if isinstance(requests, dict):
        requests = [requests]
    if not isinstance(requests, list):
        return []
    return [request for request in requests if isinstance(request, dict) and request.get("url")]


def followup_client_event_id(item: dict[str, Any], url: str) -> str:
    event = item.get("event") or {}
    parent_key = str(event.get("id") or dedupe_key(item) or item.get("input_url") or "")
    seed = f"{parent_key}\0{canonical_url(url)}"
    return "digest-followup-" + hashlib.sha256(seed.encode("utf-8")).hexdigest()[:48]


def build_followup_event(item: dict[str, Any], request: dict[str, Any], url: str, depth: int, created_at: str) -> dict[str, Any]:
    event = item.get("event") or {}
    parent_title = ((item.get("summary") or {}).get("title") or (item.get("fetch") or {}).get("title") or item.get("input_url") or "parent article")
    reason = str(request.get("reason") or "原典候補")
    return {
        "specversion": "1.0",
        "type": EVENT_TYPE,
        "id": str(uuid.uuid4()),
        "source": "url-daily-digest",
        "time": created_at,
        "subject": url,
        "data": {
            "url": url,
            "note": f"原典候補: {parent_title}",
            "client_event_id": followup_client_event_id(item, url),
            "digest_followup": {
                "kind": str(request.get("kind") or "primary_source"),
                "parent_event_id": event.get("id") or "",
                "parent_url": item.get("input_url") or "",
                "parent_canonical_url": dedupe_key(item),
                "depth": depth,
                "reason": reason,
                "enqueued_by": "url-daily-digest",
                "created_at": created_at,
            },
        },
    }


def default_followup_results_path(summaries_path: Any) -> str:
    paths = [path for path in batch_paths(summaries_path) if path]
    if paths:
        return str(Path(paths[0]).with_name("followup-enqueue-results.json"))
    return "/tmp/url-daily-digest/followup-enqueue-results.json"


def enqueue_followups(args: argparse.Namespace) -> None:
    batch = load_batches(args.batch)
    summaries = load_summaries(args.summaries)
    created_at = datetime.now(timezone.utc).isoformat()
    results: list[dict[str, Any]] = []
    seen_requests: set[tuple[str, str]] = set()

    for item in batch.get("items") or []:
        summary = summary_for(item, summaries)
        requests = followup_requests_for(summary)
        if not requests:
            continue
        parent_key = state_key(item)
        parent_depth = followup_depth(followup_meta(item)) if followup_meta(item) else 0
        for request in requests:
            raw_url = str(request.get("url") or "").strip()
            url = canonical_url(raw_url)
            result: dict[str, Any] = {
                "parent_state_key": parent_key,
                "parent_message_id": item.get("message_id"),
                "parent_event_id": (item.get("event") or {}).get("id"),
                "url": url,
                "ok": False,
                "skipped": "",
                "error": "",
                "event_id": "",
                "client_event_id": "",
            }
            dedupe_request_key = (parent_key, url)
            if not item.get("valid"):
                result["skipped"] = "parent message is invalid"
                result["ok"] = True
            elif parent_depth >= MAX_FOLLOWUP_DEPTH:
                result["skipped"] = "follow-up depth limit reached"
                result["ok"] = True
            elif not url.startswith(("http://", "https://")):
                result["error"] = "follow-up URL must be http or https"
            elif url == dedupe_key(item):
                result["skipped"] = "follow-up URL is the parent URL"
                result["ok"] = True
            elif dedupe_request_key in seen_requests:
                result["skipped"] = "duplicate follow-up request in this batch"
                result["ok"] = True
            else:
                seen_requests.add(dedupe_request_key)
                try:
                    validate_public_url(url)
                    event = build_followup_event(item, request, url, parent_depth + 1, created_at)
                    result["event_id"] = event["id"]
                    result["client_event_id"] = event["data"]["client_event_id"]
                    if not args.dry_run:
                        cloudflare_api(
                            f"queues/{batch['queue_id']}/messages",
                            method="POST",
                            body={"body": event, "content_type": "json"},
                        )
                    result["ok"] = True
                except Exception as error:
                    result["error"] = f"{type(error).__name__}: {error}"
            results.append(result)

    out = Path(args.out or default_followup_results_path(args.summaries))
    payload = {
        "version": 1,
        "created_at": created_at,
        "queue_id": batch.get("queue_id"),
        "queue_name": batch.get("queue_name"),
        "dry_run": bool(args.dry_run),
        "results": results,
    }
    write_json_private(out, payload)
    errors = [result for result in results if not result.get("ok")]
    print(
        json.dumps(
            {
                "requested": len(results),
                "enqueued": sum(1 for result in results if result.get("ok") and not result.get("skipped")),
                "skipped": sum(1 for result in results if result.get("skipped")),
                "errors": len(errors),
                "out": str(out),
                "dry_run": bool(args.dry_run),
            },
            ensure_ascii=False,
        )
    )
    if errors:
        raise SystemExit(1)


def load_followup_results(path: str) -> dict[str, Any]:
    if not path:
        return {"results": []}
    result_path = Path(path)
    if not result_path.exists():
        return {"results": []}
    data = json.loads(result_path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return {"results": data}
    return data if isinstance(data, dict) else {"results": []}


def followup_requests_succeeded(item: dict[str, Any], summary: dict[str, Any], followup_results: dict[str, Any]) -> bool:
    requests = followup_requests_for(summary)
    if not requests:
        return True
    if followup_results.get("dry_run"):
        return False
    parent_key = state_key(item)
    results = followup_results.get("results") or []
    for request in requests:
        url = canonical_url(str(request.get("url") or ""))
        matched = any(
            result.get("ok")
            and result.get("parent_state_key") == parent_key
            and canonical_url(str(result.get("url") or "")) == url
            for result in results
        )
        if not matched:
            return False
    return True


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
    batch = load_batches(args.batch)
    summaries = load_summaries(args.summaries)
    followup_results = load_followup_results(args.followup_results)
    acks = []
    retries = []
    decisions = []
    for item in batch.get("items") or []:
        lease_id = item.get("lease_id")
        if not lease_id:
            continue
        summary = summary_for(item, summaries)
        should_ack = summary.get("ack") if isinstance(summary.get("ack"), bool) else item_ack_default(item)
        if should_ack and not followup_requests_succeeded(item, summary, followup_results):
            should_ack = False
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

    enqueue_parser = subparsers.add_parser("enqueue-followups", help="enqueue structured follow-up URL requests as new queue events")
    enqueue_parser.add_argument("--batch", required=True, action="append")
    enqueue_parser.add_argument("--summaries", required=True, action="append")
    enqueue_parser.add_argument("--out", default="")
    enqueue_parser.add_argument("--dry-run", action="store_true")
    enqueue_parser.set_defaults(func=enqueue_followups)

    render_parser = subparsers.add_parser("render", help="render batch JSON and summaries as HTML")
    render_parser.add_argument("--batch", required=True, action="append")
    render_parser.add_argument("--summaries", default=[], action="append")
    render_parser.add_argument("--output", required=True)
    render_parser.add_argument("--merge-html", default="", help="existing digest HTML whose embedded entries are merged before rendering")
    render_parser.set_defaults(func=render)

    publish_parser = subparsers.add_parser("publish", help="merge, render, and upload the digest as a dated issue artifact")
    publish_parser.add_argument("--batch", required=True, action="append")
    publish_parser.add_argument("--summaries", default=[], action="append")
    publish_parser.add_argument("--output", required=True)
    publish_parser.add_argument("--issue", required=True)
    publish_parser.add_argument("--artifact-name", default="")
    publish_parser.add_argument("--repo", default="podhmo/html-sandbox")
    publish_parser.add_argument("--gh", default=os.environ.get("GH_BIN", "gh"))
    publish_parser.set_defaults(func=publish)

    ack_parser = subparsers.add_parser("ack", help="ack represented messages after artifact upload")
    ack_parser.add_argument("--batch", required=True, action="append")
    ack_parser.add_argument("--summaries", default=[], action="append")
    ack_parser.add_argument("--followup-results", default="")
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
