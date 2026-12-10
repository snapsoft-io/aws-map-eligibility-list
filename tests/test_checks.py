"""Each check in eligibility_list.rules.problems catches what it is meant to catch."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from eligibility_list.rules import (
    CASES_FILE,
    RULES_FILE,
    SCHEMA_FILE,
    Eligibility,
    classify,
    dumps,
    load_json,
    problems,
)

SCHEMA = load_json(SCHEMA_FILE)
CASES = load_json(CASES_FILE)


@pytest.fixture
def rules() -> dict[str, Any]:
    return copy.deepcopy(load_json(RULES_FILE))


def test_reports_a_missing_required_field(rules: dict[str, Any]) -> None:
    del rules["version"]
    assert problems(rules, SCHEMA, CASES) == ["schema: (root): 'version' is a required property"]


def test_reports_an_unknown_service_field_with_its_location(rules: dict[str, Any]) -> None:
    rules["services"]["AWS Lambda"]["exclude"] = ["Edge"]
    [problem] = problems(rules, SCHEMA, CASES)
    assert problem.startswith("schema: services/AWS Lambda: Additional properties are not allowed")


def test_reports_an_empty_pattern_list(rules: dict[str, Any]) -> None:
    rules["services"]["AWS Lambda"]["exclude_usage"] = []
    [problem] = problems(rules, SCHEMA, CASES)
    assert problem.startswith("schema: services/AWS Lambda/exclude_usage:")


def test_reports_a_pattern_that_does_not_compile(rules: dict[str, Any]) -> None:
    rules["services"]["AWS Lambda"]["exclude_usage"] = ["Lambda-Edge("]
    [problem] = problems(rules, SCHEMA, CASES)
    assert problem.startswith("pattern does not compile: AWS Lambda exclude_usage: 'Lambda-Edge('")


def test_reports_a_version_for_another_list(rules: dict[str, Any]) -> None:
    rules["source_version"], rules["version"] = "2026-10-26", "2026-12-02"
    assert problems(rules, SCHEMA, CASES) == ["version 2026-12-02 is not for source_version 2026-10-26"]


def test_accepts_a_fix_release_for_the_same_list(rules: dict[str, Any]) -> None:
    rules["version"] = f"{rules['source_version']}.1"
    assert problems(rules, SCHEMA, CASES) == []


def test_reports_an_invalid_date_that_matches_the_pattern(rules: dict[str, Any]) -> None:
    rules["version"] = "2026-13-01"
    [problem] = problems(rules, SCHEMA, CASES)
    assert "month must be in 1..12" in problem


def test_reports_a_service_in_both_lists(rules: dict[str, Any]) -> None:
    rules["ineligible_services"].append("AWS Lambda")
    assert problems(rules, SCHEMA, CASES) == ["in both services and ineligible_services: AWS Lambda"]


def test_reports_a_rule_change_that_breaks_a_known_case(rules: dict[str, Any]) -> None:
    del rules["services"]["Amazon Simple Storage Service"]["include_usage"]
    assert problems(rules, SCHEMA, CASES) == [
        "known case: Amazon Simple Storage Service / Requests-Tier1 is eligible, expected not_eligible"
    ]


def test_global_exclusion_applies_to_every_service(rules: dict[str, Any]) -> None:
    assert classify(rules, "AWS Lambda", "USE1-DataTransfer-Out-Bytes") is Eligibility.NOT_ELIGIBLE


def test_dumps_keeps_one_service_per_line_and_a_stable_field_order() -> None:
    data = {
        "source": "https://example.invalid/list.pdf",
        "source_version": "2026-12-02",
        "version": "2026-12-02",
        "comment": "c",
        "global_exclude_usage": ["DataTransfer"],
        "services": {"Amazon S3 – test": {"note": "n", "include_usage": ["TimedStorage"], "product_code": "AmazonS3"}},
        "ineligible_services": ["Tax"],
    }
    assert dumps(data) == (
        "{\n"
        '  "source": "https://example.invalid/list.pdf",\n'
        '  "source_version": "2026-12-02",\n'
        '  "version": "2026-12-02",\n'
        '  "comment": "c",\n'
        '  "global_exclude_usage": [\n'
        '    "DataTransfer"\n'
        "  ],\n"
        '  "services": {\n'
        '    "Amazon S3 – test": {"product_code": "AmazonS3", "include_usage": ["TimedStorage"], "note": "n"}\n'
        "  },\n"
        '  "ineligible_services": [\n'
        '    "Tax"\n'
        "  ]\n"
        "}\n"
    )
