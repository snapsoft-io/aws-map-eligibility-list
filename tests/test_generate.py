"""The Claude request, the handling of its answer, and the assembled rules file."""

from __future__ import annotations

import copy
from datetime import date
from typing import Any

import pytest
from fakes import FakeStream, answer_from, message

from eligibility_list.aws_list import AwsList
from eligibility_list.generate import MODEL, OUTPUT_SCHEMA, GenerationError, assemble, request, send
from eligibility_list.rules import RULES_FILE, load_json

RULES = load_json(RULES_FILE)
AWS_LIST = AwsList(b"%PDF-fake", date(2026, 12, 2), "c" * 64)


def test_request_pins_the_model_and_names_no_fallback() -> None:
    params = request(AWS_LIST, RULES, "definition")
    assert params["model"] == MODEL == "claude-opus-5-5"
    assert "fallbacks" not in params and "betas" not in params
    assert params["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": OUTPUT_SCHEMA}}


def test_request_sends_the_pdf_and_the_current_rules() -> None:
    document, instructions = request(AWS_LIST, RULES, "the README rules")["messages"][0]["content"]
    assert document["source"] == {"type": "base64", "media_type": "application/pdf", "data": "JVBERi1mYWtl"}
    assert f'"source_version": "{RULES["source_version"]}"' in instructions["text"]
    assert "the README rules" in instructions["text"]
    assert '"Last Updated" 2026-12-02' in instructions["text"]


def test_every_object_in_the_output_schema_forbids_extra_fields() -> None:
    def objects(schema: dict[str, Any]) -> list[dict[str, Any]]:
        found = [schema] if schema.get("type") == "object" else []
        for child in [*schema.get("properties", {}).values(), *([schema["items"]] if "items" in schema else [])]:
            found += objects(child)
        return found

    assert all(
        obj["additionalProperties"] is False and set(obj["required"]) == set(obj["properties"])
        for obj in objects(OUTPUT_SCHEMA)
    )


def test_send_returns_the_parsed_answer_and_usage() -> None:
    answer = answer_from(RULES)
    generated = send({"model": MODEL}, FakeStream(message(answer)))
    assert generated.answer == answer
    assert (generated.model, generated.input_tokens, generated.output_tokens) == (MODEL, 30_000, 9_000)


@pytest.mark.parametrize(
    ("final", "error"),
    [
        (message({}, stop_reason="refusal"), "'refusal'"),
        (message({}, stop_reason="max_tokens"), "'max_tokens'"),
        (message(None), "no text block"),
        (message(text="not json"), "not JSON"),
        (message({}, model="claude-opus-5"), "answered by claude-opus-5"),
    ],
)
def test_send_fails_unless_the_pinned_model_finished(final: Any, error: str) -> None:
    with pytest.raises(GenerationError, match=error):
        send({"model": MODEL}, FakeStream(final))


def test_assemble_sets_the_version_fields_by_code() -> None:
    new = assemble(RULES, answer_from(RULES), AWS_LIST, ["2026-10-26"])
    assert (new["source_version"], new["version"], new["source_sha256"]) == ("2026-12-02", "2026-12-02", "c" * 64)


def test_assemble_gives_a_fix_for_a_released_list_a_revision() -> None:
    assert assemble(RULES, answer_from(RULES), AWS_LIST, ["2026-12-02"])["version"] == "2026-12-02.1"


def test_assemble_reproduces_unchanged_rules_exactly() -> None:
    new = assemble(RULES, answer_from(RULES), AWS_LIST, [])
    assert new["services"] == RULES["services"]
    assert list(new["services"]) == list(RULES["services"])


def test_assemble_keeps_existing_order_and_appends_new_services() -> None:
    answer = answer_from(RULES)
    answer["services"].reverse()
    answer["services"].insert(
        0, {"name": "Amazon New", "product_code": "AmazonNew", "include_usage": [], "exclude_usage": [], "note": ""}
    )
    names = list(assemble(RULES, answer, AWS_LIST, [])["services"])
    assert names[:-1] == list(RULES["services"]) and names[-1] == "Amazon New"


def test_assemble_drops_empty_fields() -> None:
    answer = answer_from(RULES)
    answer["services"] = [{"name": "X", "product_code": "X", "include_usage": [], "exclude_usage": [], "note": ""}]
    assert assemble(RULES, answer, AWS_LIST, [])["services"] == {"X": {"product_code": "X"}}


def test_assemble_refuses_a_service_listed_twice() -> None:
    answer = answer_from(RULES)
    answer["services"].append(copy.deepcopy(answer["services"][0]))
    with pytest.raises(GenerationError, match="listed twice: Amazon API Gateway"):
        assemble(RULES, answer, AWS_LIST, [])
