"""Decide whether ``main`` needs a release, and prepare its assets.

``python -m eligibility_list.release --output-dir DIR`` runs on every push to ``main`` that touches the rules, and
in CI (``--check``). A version that is already tagged must carry the same rules as that tag, so a rules change
cannot slip in without a new version. ``version`` itself is left out of the comparison: release 2026-10-26 predates
the field.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from eligibility_list import changelog, rules, versions


class ReleaseError(Exception):
    """main is not in a releasable state."""


@dataclass(frozen=True)
class Plan:
    version: str
    release: bool


def plan(current: dict[str, Any], tags: list[str], tagged_rules: Callable[[str], dict[str, Any]]) -> Plan:
    """Return whether ``current`` needs a new release; raises ReleaseError if it is inconsistent with the tags."""
    version = current["version"]
    released = [tag for tag in tags if _is_version(tag)]
    if version in released:
        if _without_version(tagged_rules(version)) != _without_version(current):
            raise ReleaseError(f"the rules differ from release {version}: give them a new version")
        return Plan(version, release=False)
    newer = [tag for tag in released if versions.parse(tag) >= versions.parse(version)]
    if newer:
        raise ReleaseError(f"version {version} is not newer than release {max(newer, key=versions.parse)}")
    return Plan(version, release=True)


def assets(rules_text: str, changelog_text: str, version: str, output_dir: Path) -> None:
    """Write the release assets and notes to ``output_dir``."""
    notes = changelog.entry(changelog_text, version)
    if notes is None:
        raise ReleaseError(f"CHANGELOG.md has no entry for {version}")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "map_eligibility.json").write_text(rules_text, encoding="utf-8")
    digest = hashlib.sha256(rules_text.encode("utf-8")).hexdigest()
    (output_dir / "map_eligibility.json.sha256").write_text(f"{digest}  map_eligibility.json\n", encoding="utf-8")
    (output_dir / "notes.md").write_text(notes + "\n", encoding="utf-8")


def _is_version(tag: str) -> bool:
    try:
        versions.parse(tag)
    except ValueError:
        return False
    return True


def _without_version(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if key != "version"}


def _git(*args: str) -> str:  # pragma: no cover - thin wrapper, exercised by CI and the release workflow
    return subprocess.run(["git", *args], cwd=rules.ROOT, check=True, capture_output=True, text=True).stdout


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - wiring of git and the file system
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="write the release assets here when a release is due")
    parser.add_argument("--check", action="store_true", help="only check consistency with the tags (CI)")
    args = parser.parse_args(argv)

    rules_text = rules.RULES_FILE.read_text(encoding="utf-8")
    current = json.loads(rules_text)
    try:
        result = plan(
            current, _git("tag", "--list").split(), lambda tag: json.loads(_git("show", f"{tag}:map_eligibility.json"))
        )
        if result.release and not args.check:
            if args.output_dir is None:
                parser.error("--output-dir is required unless --check")
            assets(
                rules_text, (rules.ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), result.version, args.output_dir
            )
    except ReleaseError as error:
        print(f"::error::{error}", file=sys.stderr)
        return 1
    print(f"version {result.version}: {'release due' if result.release else 'already released'}")
    if not args.check:
        path = os.environ.get("GITHUB_OUTPUT")
        if path:
            with open(path, "a", encoding="utf-8") as output:
                output.write(f"release={'true' if result.release else 'false'}\nversion={result.version}\n")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
