"""CHANGELOG.md: one ``## <version>`` entry per release, newest first; the release notes come from it."""

from __future__ import annotations

import re


def add_entry(changelog: str, version: str, body: str) -> str:
    """Return the changelog with an entry for ``version`` before the newest one."""
    if entry(changelog, version) is not None:
        raise ValueError(f"CHANGELOG.md already has an entry for {version}")
    first = re.search(r"^## ", changelog, flags=re.MULTILINE)
    new = f"## {version}\n\n{body.strip()}\n\n"
    if first is None:
        return changelog.rstrip("\n") + "\n\n" + new.rstrip("\n") + "\n"
    return changelog[: first.start()] + new + changelog[first.start() :]


def entry(changelog: str, version: str) -> str | None:
    """Return the body of the entry for ``version``, or None if there is none."""
    match = re.search(rf"^## {re.escape(version)}\n(.*?)(?=^## |\Z)", changelog, flags=re.MULTILINE | re.DOTALL)
    return match.group(1).strip() if match else None
