"""Release planning, assets, the changelog and the rule diff."""

from __future__ import annotations

import copy
import hashlib
from pathlib import Path
from typing import Any

import pytest

from eligibility_list.changelog import add_entry, entry
from eligibility_list.diff import rule_diff
from eligibility_list.release import ReleaseError, assets, plan
from eligibility_list.rules import RULES_FILE, load_json

RULES = load_json(RULES_FILE)
VERSION = RULES["version"]


def _tagged(data: dict[str, Any]):
    return lambda tag: data


def test_released_version_with_the_same_rules_needs_no_release() -> None:
    without_version = {k: v for k, v in RULES.items() if k != "version"}  # as release 2026-10-26 was published
    assert plan(RULES, [VERSION], _tagged(without_version)).release is False


def test_changed_rules_under_a_released_version_are_refused() -> None:
    changed = copy.deepcopy(RULES)
    changed["ineligible_services"].append("Amazon Something")
    with pytest.raises(ReleaseError, match=f"differ from release {VERSION}"):
        plan(changed, [VERSION], _tagged(RULES))


def test_a_new_version_is_released() -> None:
    newer = RULES | {"source_version": "2026-12-02", "version": "2026-12-02"}
    assert plan(newer, ["2026-10-26", "not-a-version"], _tagged(RULES)).release is True


def test_a_version_older_than_the_latest_release_is_refused() -> None:
    older = RULES | {"source_version": "2026-10-26", "version": "2026-10-26"}
    with pytest.raises(ReleaseError, match="not newer than release 2026-12-02"):
        plan(older, ["2026-12-02"], _tagged(RULES))


def test_assets_carry_the_rules_their_checksum_and_the_notes(tmp_path: Path) -> None:
    changelog = "# Changelog\n\n## 2026-12-02\n\n- No rule changes.\n\n## 2026-10-26\n\nFirst release.\n"
    assets('{"a": 1}\n', changelog, "2026-12-02", tmp_path)
    digest = hashlib.sha256(b'{"a": 1}\n').hexdigest()
    assert (tmp_path / "map_eligibility.json.sha256").read_text() == f"{digest}  map_eligibility.json\n"
    assert (tmp_path / "map_eligibility.json").read_text() == '{"a": 1}\n'
    assert (tmp_path / "notes.md").read_text() == "- No rule changes.\n"


def test_assets_need_a_changelog_entry(tmp_path: Path) -> None:
    with pytest.raises(ReleaseError, match="no entry for 2026-12-02"):
        assets("{}", "# Changelog\n", "2026-12-02", tmp_path)


def test_add_entry_puts_the_new_version_first() -> None:
    changelog = "# Changelog\n\nIntro.\n\n## 2026-10-26\n\nFirst release.\n"
    updated = add_entry(changelog, "2026-12-02", "- Bedrock models added.\n")
    assert (
        updated
        == "# Changelog\n\nIntro.\n\n## 2026-12-02\n\n- Bedrock models added.\n\n## 2026-10-26\n\nFirst release.\n"
    )
    assert entry(updated, "2026-10-26") == "First release."


def test_add_entry_to_an_empty_changelog() -> None:
    assert add_entry("# Changelog\n", "2026-12-02", "x") == "# Changelog\n\n## 2026-12-02\n\nx\n"


def test_add_entry_refuses_a_duplicate() -> None:
    with pytest.raises(ValueError, match="already has an entry"):
        add_entry("## 2026-12-02\n\nx\n", "2026-12-02", "y")


def test_rule_diff_lists_each_change() -> None:
    new = copy.deepcopy(RULES)
    new["services"]["AWS Lambda"]["exclude_usage"] = ["Lambda-Edge", "Provisioned"]
    del new["services"]["Amazon Kendra"]
    new["services"]["Amazon New"] = {"product_code": "AmazonNew"}
    new["ineligible_services"].append("Amazon Kendra")
    assert rule_diff(RULES, new) == [
        '- Added service `Amazon New`: `{"product_code": "AmazonNew"}`',
        '- Removed service `Amazon Kendra` (was `{"product_code": "AmazonKendra"}`)',
        '- `AWS Lambda` exclude_usage: `["Lambda-Edge"]` → `["Lambda-Edge", "Provisioned"]`',
        "- ineligible_services: added `Amazon Kendra`",
    ]


def test_rule_diff_ignores_metadata() -> None:
    assert rule_diff(RULES, RULES | {"source_version": "2026-12-02", "version": "2026-12-02"}) == []
