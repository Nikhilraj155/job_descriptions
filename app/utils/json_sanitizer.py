import json
import re
from typing import Callable

from starlette.types import ASGIApp, Receive, Scope, Send
from starlette.datastructures import Headers


_CONTROL_CHAR_RE = re.compile(r'[\x00-\x1f]')


def escape_control_chars(raw_text: str) -> str:
    result = []
    in_string = False
    escape_next = False
    for ch in raw_text:
        if escape_next:
            result.append(ch)
            escape_next = False
            continue
        if ch == '\\':
            result.append(ch)
            escape_next = True
            continue
        if ch == '"' and not escape_next:
            in_string = not in_string
            result.append(ch)
            continue
        if in_string and ord(ch) < 0x20:
            if ch == '\n':
                result.append('\\n')
            elif ch == '\r':
                result.append('\\r')
            elif ch == '\t':
                result.append('\\t')
            else:
                pass
        else:
            result.append(ch)
    return ''.join(result)


def sanitize_if_needed(body: bytes) -> bytes:
    try:
        json.loads(body)
        return body
    except json.JSONDecodeError:
        pass

    text = body.decode("utf-8", errors="replace")
    sanitized = escape_control_chars(text)
    try:
        json.loads(sanitized)
        return sanitized.encode("utf-8")
    except json.JSONDecodeError:
        return body


class JSONControlCharSanitizer:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = Headers(scope=scope)
        content_type = headers.get("content-type", "")

        if not content_type.startswith("application/json") or scope["method"] not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return

        chunks = []
        more_body = True
        sanitized_body = None
        sanitized_sent = False

        async def receive_wrapper():
            nonlocal more_body, sanitized_body, sanitized_sent
            if sanitized_sent:
                return {"type": "http.request", "body": b"", "more_body": False}

            while more_body:
                event = await receive()
                if event["type"] == "http.request":
                    chunk = event.get("body", b"")
                    if chunk:
                        chunks.append(chunk)
                    more_body = event.get("more_body", False)
                    if not more_body:
                        full_body = b"".join(chunks)
                        sanitized_body = sanitize_if_needed(full_body)
                        sanitized_sent = True
                        return {"type": "http.request", "body": sanitized_body, "more_body": False}
                else:
                    return event

            return {"type": "http.request", "body": b"", "more_body": False}

        await self.app(scope, receive_wrapper, send)
