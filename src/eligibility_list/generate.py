"""Ask Claude for the rules of a new AWS list, and turn its answer into a rules file.

One Messages API call: no tools, no agent, structured output. The model is pinned and nothing falls back to another
model, because another model can produce different rules (decided 2026-12-07); a refusal, a truncated answer or an
API error fails the run. Claude's answer is untrusted input: ``assemble`` builds the file, and the caller validates
it with ``rules.problems`` before anything is written.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from eligibility_list import versions
from eligibility_list.aws_list import AwsList

MODEL = "claude-opus-5-5"
MAX_TOKENS = 64_000

_SERVICE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["name", "product_code", "include_usage", "exclude_usage", "note"],
    "properties": {
        "name": {"type": "string", "description": "Service name as AWS Cost Explorer reports it (SERVICE dimension)"},
        "product_code": {"type": "string", "description": "Product service code from the AWS list"},
        "include_usage": {"type": "array", "items": {"type": "string"}, "description": "Empty if all usage counts"},
        "exclude_usage": {"type": "array", "items": {"type": "string"}, "description": "Empty if none"},
        "note": {"type": "string", "description": "Short note; empty if none"},
    },
}
# Services come back as a list: structured outputs cannot describe an object with arbitrary keys.
OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["services", "ineligible_services", "global_exclude_usage", "changelog", "needs_human"],
    "properties": {
        "services": {"type": "array", "items": _SERVICE},
        "ineligible_services": {"type": "array", "items": {"type": "string"}},
        "global_exclude_usage": {"type": "array", "items": {"type": "string"}},
        "changelog": {"type": "string"},
        "needs_human": {"type": "array", "items": {"type": "string"}},
    },
}

SYSTEM = """\
You maintain machine-readable rules derived from the AWS MAP Included Services list (a PDF). The rules decide, for \
each AWS Cost Explorer line (service, usage type), whether its spend counts towards MAP. You update the rules when \
AWS revises the list. People review your answer before it is published, and they rely on it being exact: change \
only what the new list changes, and say plainly what you could not decide."""

INSTRUCTIONS = """\
The PDF above is the current AWS MAP Included Services list, "Last Updated" {last_updated}. The current rules follow \
the list of {source_version}:

<current_rules>
{rules}
</current_rules>

How the rules are read (from the repository README):

<rules_definition>
{definition}
</rules_definition>

Return the complete rule set for the new list.

- Start from the current rules and change only what the new list changes. Use the list's changelog entries dated \
after {source_version}, and compare the "AWS Migrations Included Services" table with the current rules. Ignore the \
"Included Services for DB&A" and "SAP and Oracle Applications" tables.
- `name` is the service name exactly as AWS Cost Explorer reports it (its SERVICE dimension), not the PDF's \
product name. Keep every existing name unchanged. For a service new to the list, give the Cost Explorer name you \
believe is right and add an item to `needs_human` saying it must be confirmed.
- `include_usage` and `exclude_usage` are Python regular expressions, matched with `search` against Cost Explorer \
usage types. Keep existing patterns unless the list changes that service's notes. If a new note cannot be expressed \
as usage-type patterns, keep the service as it is and add a `needs_human` item.
- Keep these approximations: KMS cross-account requests count as eligible; "Eligible for inclusion and can be tagged \
after <date>" notes are not applied; Amazon Bedrock stays one eligible service ("Amazon Bedrock") without per-model \
rules, so changes to the Bedrock foundation models table are not rule changes.
- Keep `global_exclude_usage` unless the list's general notes change. Keep `ineligible_services`, and add a service \
that the new list removes.
- Keep the services in their current order; put new services at the end.
- `changelog`: Markdown bullets, no heading. First the rule changes; if there are none, a bullet saying so. Then the \
list's own changes since {source_version} that do not change the rules (for example new Bedrock models), one bullet \
each.
- `needs_human`: one item per point a maintainer must check or decide; empty if none."""


class GenerationError(Exception):
    """Claude did not return a usable answer; the run fails and nothing is written."""


@dataclass(frozen=True)
class Generated:
    model: str
    answer: dict[str, Any]
    input_tokens: int
    output_tokens: int


def request(aws_list: AwsList, rules: dict[str, Any], definition: str) -> dict[str, Any]:
    """Return the Messages API request for the new list."""
    instructions = INSTRUCTIONS.format(
        last_updated=aws_list.last_updated.isoformat(),
        source_version=rules["source_version"],
        rules=json.dumps(rules, indent=2, ensure_ascii=False),
        definition=definition.strip(),
    )
    pdf = base64.standard_b64encode(aws_list.pdf).decode("ascii")
    return {
        "model": MODEL,
        "max_tokens": MAX_TOKENS,
        "thinking": {"type": "adaptive"},
        "output_config": {"effort": "high", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}},
        "system": SYSTEM,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": pdf}},
                    {"type": "text", "text": instructions},
                ],
            }
        ],
    }


def send(params: dict[str, Any], stream: Callable[..., Any]) -> Generated:
    """Return Claude's parsed answer; raises GenerationError unless it finished normally."""
    with stream(**params) as response:
        message = response.get_final_message()
    # The request names no fallback, so this only guards against an unexpected substitution.
    if not message.model.startswith(MODEL):
        raise GenerationError(f"answered by {message.model}, expected {MODEL}")
    if message.stop_reason != "end_turn":
        details = getattr(message, "stop_details", None)
        raise GenerationError(f"Claude stopped with {message.stop_reason!r} ({details})")
    text = next((block.text for block in message.content if block.type == "text"), None)
    if text is None:
        raise GenerationError("Claude's answer has no text block")
    try:
        answer = json.loads(text)
    except json.JSONDecodeError as error:
        raise GenerationError(f"Claude's answer is not JSON: {error}") from error
    return Generated(MODEL, answer, message.usage.input_tokens, message.usage.output_tokens)


def assemble(current: dict[str, Any], answer: dict[str, Any], aws_list: AwsList, released: list[str]) -> dict[str, Any]:
    """Return the new rules file: Claude's rules, with the version fields set by code."""
    services: dict[str, dict[str, Any]] = {}
    for service in answer["services"]:
        name = service["name"]
        if name in services:
            raise GenerationError(f"service listed twice: {name}")
        rule: dict[str, Any] = {"product_code": service["product_code"]}
        for field in ("include_usage", "exclude_usage"):
            if service[field]:
                rule[field] = service[field]
        if service["note"]:
            rule["note"] = service["note"]
        services[name] = rule
    # Existing services keep their place, so the pull request diff shows only real changes.
    ordered = {name: services[name] for name in current["services"] if name in services}
    ordered |= {name: rule for name, rule in services.items() if name not in ordered}
    source_version = aws_list.last_updated.isoformat()
    return {
        "source": current["source"],
        "source_version": source_version,
        "version": versions.next_version(source_version, released),
        "source_sha256": aws_list.text_sha256,
        "comment": current["comment"],
        "global_exclude_usage": answer["global_exclude_usage"],
        "services": ordered,
        "ineligible_services": answer["ineligible_services"],
    }
