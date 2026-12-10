"""Download the AWS MAP Included Services list and tell whether it changed since the rules were made.

Change detection needs no model call: the list's "Last Updated" date is compared with ``source_version``, and a
hash of its text with ``source_sha256``. The text is hashed rather than the file, because AWS can re-upload the same
document with different bytes.
"""

from __future__ import annotations

import hashlib
import io
import re
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from pypdf import PdfReader

LIST_URL = (
    "https://s3-us-west-2.amazonaws.com/map-2.0-customer-documentation/included-services/MAP_Included_Services_List.pdf"
)
_MAX_DOWNLOAD_BYTES = 20_000_000
_TIMEOUT_SECONDS = 60
_LAST_UPDATED = re.compile(r"Last Updated on (\d{1,2} [A-Z][a-z]+ \d{4})")


class ListError(Exception):
    """The list could not be downloaded or read."""


@dataclass(frozen=True)
class AwsList:
    pdf: bytes
    last_updated: date
    text_sha256: str


def http_get(url: str) -> bytes:
    """Return the body of an anonymous HTTPS GET, at most 20 MB."""
    if not url.startswith("https://"):
        raise ListError(f"refusing a non-HTTPS URL: {url}")
    try:
        with urllib.request.urlopen(url, timeout=_TIMEOUT_SECONDS) as response:  # HTTPS only, checked above
            body = response.read(_MAX_DOWNLOAD_BYTES + 1)
    except OSError as error:
        raise ListError(f"download failed: {url}: {error}") from error
    if len(body) > _MAX_DOWNLOAD_BYTES:
        raise ListError(f"{url} is larger than {_MAX_DOWNLOAD_BYTES} bytes")
    return body


def fetch(url: str = LIST_URL, get: Callable[[str], bytes] = http_get) -> AwsList:
    """Return the list with its "Last Updated" date and text hash."""
    return read(get(url))


def read(pdf: bytes) -> AwsList:
    """Return the list's "Last Updated" date and text hash; raises ListError if the PDF cannot be read."""
    try:
        pages = PdfReader(io.BytesIO(pdf)).pages
        text = "\n".join(page.extract_text() or "" for page in pages)
    except Exception as error:  # pypdf raises many types for a damaged file; all mean "cannot read"
        raise ListError(f"cannot read the PDF: {error}") from error
    normalized = " ".join(text.split())
    match = _LAST_UPDATED.search(normalized)
    if not match:
        raise ListError('no "Last Updated on <day> <month> <year>" in the PDF text')
    last_updated = datetime.strptime(match.group(1), "%d %B %Y").date()
    return AwsList(pdf, last_updated, hashlib.sha256(normalized.encode()).hexdigest())


def changed(rules: dict[str, Any], aws_list: AwsList) -> bool:
    """Return whether the list differs from the one the rules were made from."""
    if aws_list.last_updated.isoformat() != rules["source_version"]:
        return True
    # Rules made before source_sha256 existed: the date is all there is to compare.
    return rules.get("source_sha256", aws_list.text_sha256) != aws_list.text_sha256
