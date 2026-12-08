"""Load, format, classify and check the eligibility rules.

``classify`` restates the rule in the README and must give the same results as the product's
``EligibilityRules.classify`` (aws-map-cost-reporter, ``infra/lambda/cost_report/eligibility.py``): patterns are
Python regular expressions, matched with ``search``. ``dumps`` is the one canonical layout of the file (one service
per line), so that a regenerated file only differs where the rules differ.
"""

from __future__ import annotations

import json
import re
from enum import StrEnum
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from eligibility_list import versions

ROOT = Path(__file__).resolve().parents[2]
RULES_FILE = ROOT / "map_eligibility.json"
SCHEMA_FILE = ROOT / "schema" / "map_eligibility.schema.json"
CASES_FILE = ROOT / "tests" / "known_cases.json"

_TOP_LEVEL_ORDER = (
    "source",
    "source_version",
    "version",
    "source_sha256",
    "comment",
    "global_exclude_usage",
    "services",
    "ineligible_services",
)
_RULE_ORDER = ("product_code", "include_usage", "exclude_usage", "note")
_PATTERN_LISTS = ("include_usage", "exclude_usage")


class Eligibility(StrEnum):
    ELIGIBLE = "eligible"
    NOT_ELIGIBLE = "not_eligible"
    #: The service is in neither list; the product reports it so that the rules get updated.
    UNCLASSIFIED = "unclassified"


def load_json(path: Path) -> Any:
    """Return the parsed JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def dumps(data: dict[str, Any]) -> str:
    """Return the rules in the canonical layout of map_eligibility.json."""
    lines = ["{"]
    keys = [key for key in _TOP_LEVEL_ORDER if key in data] + sorted(set(data) - set(_TOP_LEVEL_ORDER))
    for index, key in enumerate(keys):
        comma = "," if index < len(keys) - 1 else ""
        value = data[key]
        if key == "services":
            lines.append('  "services": {')
            for position, (name, rule) in enumerate(value.items()):
                ordered = {field: rule[field] for field in _RULE_ORDER if field in rule}
                ordered |= {field: rule[field] for field in sorted(rule) if field not in _RULE_ORDER}
                item_comma = "," if position < len(value) - 1 else ""
                lines.append(f"    {_json(name)}: {_json(ordered)}{item_comma}")
            lines.append(f"  }}{comma}")
        elif isinstance(value, list):
            lines.append(f"  {_json(key)}: [")
            lines.extend(f"    {_json(item)}{',' if i < len(value) - 1 else ''}" for i, item in enumerate(value))
            lines.append(f"  ]{comma}")
        else:
            lines.append(f"  {_json(key)}: {_json(value)}{comma}")
    lines.append("}")
    return "\n".join(lines) + "\n"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _compile(patterns: list[str] | None) -> re.Pattern[str] | None:
    return re.compile("|".join(f"(?:{p})" for p in patterns)) if patterns else None


def classify(data: dict[str, Any], service: str, usage_type: str) -> Eligibility:
    """Return whether a Cost Explorer (service, usage type) line counts under these rules."""
    rule = data["services"].get(service)
    if rule is None:
        ineligible = service in data.get("ineligible_services", [])
        return Eligibility.NOT_ELIGIBLE if ineligible else Eligibility.UNCLASSIFIED
    for patterns, must_match in (
        (data.get("global_exclude_usage"), False),
        (rule.get("include_usage"), True),
        (rule.get("exclude_usage"), False),
    ):
        compiled = _compile(patterns)
        if compiled and bool(compiled.search(usage_type)) is not must_match:
            return Eligibility.NOT_ELIGIBLE
    return Eligibility.ELIGIBLE


def problems(data: Any, schema: dict[str, Any], cases: list[dict[str, str]]) -> list[str]:
    """Return every problem found in the rules; an empty list means they can be released."""
    found = [
        f"schema: {'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in _schema_errors(data, schema)
    ]
    if found:
        return found  # The checks below assume the shape the schema guarantees.
    found += _pattern_problems(data)
    if found:
        return found
    found += _version_problems(data)
    overlap = sorted(set(data["services"]) & set(data["ineligible_services"]))
    if overlap:
        found.append(f"in both services and ineligible_services: {', '.join(overlap)}")
    for case in cases:
        actual = classify(data, case["service"], case["usage_type"])
        if actual != case["expected"]:
            found.append(
                f"known case: {case['service']} / {case['usage_type']} is {actual}, expected {case['expected']}"
            )
    return found


def _schema_errors(data: Any, schema: dict[str, Any]) -> list[Any]:
    return sorted(Draft202012Validator(schema).iter_errors(data), key=lambda error: list(error.absolute_path))


def _pattern_problems(data: dict[str, Any]) -> list[str]:
    located = [("global_exclude_usage", pattern) for pattern in data["global_exclude_usage"]]
    for name, rule in data["services"].items():
        located += [(f"{name} {field}", pattern) for field in _PATTERN_LISTS for pattern in rule.get(field, [])]
    found = []
    for where, pattern in located:
        try:
            re.compile(pattern)
        except re.error as error:
            found.append(f"pattern does not compile: {where}: {pattern!r}: {error}")
    return found


def _version_problems(data: dict[str, Any]) -> list[str]:
    try:
        list_date, _ = versions.parse(data["version"])
    except ValueError as error:
        return [str(error)]
    if list_date.isoformat() != data["source_version"]:
        return [f"version {data['version']} is not for source_version {data['source_version']}"]
    return []
