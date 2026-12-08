"""The published rules file: valid, canonical, and giving the expected result for every known case."""

from __future__ import annotations

import pytest

from eligibility_list.rules import CASES_FILE, RULES_FILE, SCHEMA_FILE, classify, dumps, load_json, problems

RULES = load_json(RULES_FILE)
CASES = load_json(CASES_FILE)


def test_rules_file_has_no_problems() -> None:
    assert problems(RULES, load_json(SCHEMA_FILE), CASES) == []


def test_rules_file_is_in_canonical_layout() -> None:
    # A regenerated file must only differ where the rules differ. To fix a failure, rewrite the file with
    # eligibility_list.rules.dumps (mise run fmt does not touch JSON).
    assert RULES_FILE.read_text(encoding="utf-8") == dumps(RULES)


@pytest.mark.parametrize("case", CASES, ids=lambda case: f"{case['service']}/{case['usage_type']}")
def test_known_case(case: dict[str, str]) -> None:
    assert classify(RULES, case["service"], case["usage_type"]) == case["expected"], case["why"]
