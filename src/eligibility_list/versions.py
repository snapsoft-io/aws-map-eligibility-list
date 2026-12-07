"""Release versions: the AWS list date, plus ``.N`` for a fix to the same list.

``2026-12-02`` is the first release for the AWS list of 2 December 2026, ``2026-12-02.1`` the next one for the same
list. Versions are compared as (date, N), never as text: as text, ``2026-12-02.10`` would sort before
``2026-12-02.2``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date

_VERSION = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:\.([1-9]\d*))?$")


def parse(version: str) -> tuple[date, int]:
    """Return (list date, revision) for a version; raises ValueError for anything else."""
    match = _VERSION.match(version)
    if not match:
        raise ValueError(f"not a version (YYYY-MM-DD or YYYY-MM-DD.N): {version!r}")
    return date.fromisoformat(match.group(1)), int(match.group(2) or 0)


def next_version(source_version: str, released: Iterable[str]) -> str:
    """Return the version for a new release of the AWS list dated ``source_version``."""
    list_date = date.fromisoformat(source_version)
    revisions = [revision for day, revision in map(parse, released) if day == list_date]
    if not revisions:
        return source_version
    return f"{source_version}.{max(revisions) + 1}"
