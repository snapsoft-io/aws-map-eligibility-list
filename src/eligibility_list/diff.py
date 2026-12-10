"""The rule changes between two rules files, as Markdown for a pull request.

Written by code, not by Claude, so reviewers can trust it as the record of what changed.
"""

from __future__ import annotations

import json
from typing import Any

_METADATA = ("source_version", "version", "source_sha256")


def rule_diff(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    """Return one Markdown bullet per changed rule; an empty list if only the metadata changed."""
    lines = []
    old_services, new_services = old["services"], new["services"]
    for name in new_services.keys() - old_services.keys():
        lines.append(f"- Added service `{name}`: `{_compact(new_services[name])}`")
    for name in old_services.keys() - new_services.keys():
        lines.append(f"- Removed service `{name}` (was `{_compact(old_services[name])}`)")
    for name in old_services.keys() & new_services.keys():
        before, after = old_services[name], new_services[name]
        for field in sorted(before.keys() | after.keys()):
            if before.get(field) != after.get(field):
                lines.append(f"- `{name}` {field}: `{_compact(before.get(field))}` → `{_compact(after.get(field))}`")
    for field in ("global_exclude_usage", "ineligible_services"):
        added = [item for item in new[field] if item not in old[field]]
        removed = [item for item in old[field] if item not in new[field]]
        lines += [f"- {field}: added `{item}`" for item in added]
        lines += [f"- {field}: removed `{item}`" for item in removed]
    return sorted(lines)


def _compact(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)
