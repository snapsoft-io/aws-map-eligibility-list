"""Test doubles: a minimal PDF writer and a fake Claude stream. No network, no API key."""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any


def make_pdf(*lines: str) -> bytes:
    """Return a one-page PDF whose text is ``lines``, readable by pypdf."""
    text_ops = " ".join(f"({line}) Tj 0 -14 Td" for line in lines)
    content = f"BT /F1 12 Tf 72 720 Td {text_ops} ET".encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        b" /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref)
    return bytes(out)


def message(
    answer: dict[str, Any] | None = None,
    *,
    stop_reason: str = "end_turn",
    model: str = "claude-opus-5-5",
    text: str | None = None,
) -> SimpleNamespace:
    """Return an object shaped like the SDK's final Message."""
    content = []
    if text is not None or answer is not None:
        content.append(SimpleNamespace(type="text", text=text if text is not None else json.dumps(answer)))
    return SimpleNamespace(
        model=model,
        stop_reason=stop_reason,
        stop_details=None,
        content=[SimpleNamespace(type="thinking", thinking=""), *content],
        usage=SimpleNamespace(input_tokens=30_000, output_tokens=9_000),
    )


class FakeStream:
    """Stands in for ``client.messages.stream``; records each request."""

    def __init__(self, final: SimpleNamespace) -> None:
        self.final = final
        self.requests: list[dict[str, Any]] = []

    @contextmanager
    def __call__(self, **params: Any) -> Iterator[SimpleNamespace]:
        self.requests.append(params)
        yield SimpleNamespace(get_final_message=lambda: self.final)


def answer_from(rules: dict[str, Any], changelog: str = "- No rule changes.", needs_human: list[str] | None = None):
    """Return a Claude answer that reproduces ``rules``."""
    return {
        "services": [
            {
                "name": name,
                "product_code": rule["product_code"],
                "include_usage": rule.get("include_usage", []),
                "exclude_usage": rule.get("exclude_usage", []),
                "note": rule.get("note", ""),
            }
            for name, rule in rules["services"].items()
        ],
        "ineligible_services": list(rules["ineligible_services"]),
        "global_exclude_usage": list(rules["global_exclude_usage"]),
        "changelog": changelog,
        "needs_human": needs_human or [],
    }
