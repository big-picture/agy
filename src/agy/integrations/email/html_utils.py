"""Shared HTML/text helpers for email integrations."""

from __future__ import annotations

import html
from email.message import Message


def html_body(msg: Message) -> str | None:
    """Find the HTML alternative without entering attachments or forwarded mail."""
    if msg.get_content_disposition() == "attachment" or msg.get_filename():
        return None
    if msg.get_content_maintype() == "multipart":
        parts = msg.get_payload()
        if isinstance(parts, list):
            for part in parts:
                body = html_body(part)
                if body is not None:
                    return body
    elif msg.get_content_type() == "text/html":
        payload = msg.get_payload(decode=True)
        if isinstance(payload, bytes):
            try:
                return payload.decode(
                    msg.get_content_charset() or "utf-8", errors="replace"
                )
            except LookupError:
                return payload.decode("utf-8", errors="replace")
    return None


def plain_to_html(text: str) -> str:
    """Escape and preserve paragraph breaks for plain text bodies."""
    escaped = html.escape((text or "").replace("\r\n", "\n"))
    escaped = escaped.replace("\n\n", "<br/><br/>")
    escaped = escaped.replace("\n", "<br/>")
    return escaped
