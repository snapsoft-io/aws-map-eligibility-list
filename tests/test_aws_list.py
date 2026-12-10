"""Reading the AWS list and detecting a change without calling Claude."""

from __future__ import annotations

from datetime import date

import pytest
from fakes import make_pdf

from eligibility_list.aws_list import AwsList, ListError, changed, fetch, http_get, read

PDF = make_pdf("AWS Migrations Included Services List", "Last Updated on 2 December 2026", "Amazon API Gateway")


def test_read_returns_the_last_updated_date() -> None:
    assert read(PDF).last_updated == date(2026, 12, 2)


def test_the_text_hash_ignores_layout_whitespace() -> None:
    same_text = make_pdf(
        "AWS Migrations Included Services List   ", "Last Updated on 2 December 2026", "Amazon API Gateway"
    )
    assert read(same_text).text_sha256 == read(PDF).text_sha256


def test_the_text_hash_changes_with_the_text() -> None:
    edited = make_pdf("AWS Migrations Included Services List", "Last Updated on 2 December 2026", "Amazon Athena")
    assert read(edited).text_sha256 != read(PDF).text_sha256


def test_read_refuses_a_file_that_is_not_a_pdf() -> None:
    with pytest.raises(ListError, match="cannot read the PDF"):
        read(b"<html>Access Denied</html>")


def test_read_refuses_a_pdf_without_a_date() -> None:
    with pytest.raises(ListError, match="Last Updated"):
        read(make_pdf("AWS Migrations Included Services List"))


def test_fetch_reads_what_it_downloads() -> None:
    assert fetch("https://example.invalid/list.pdf", lambda url: PDF).last_updated == date(2026, 12, 2)


def test_http_get_refuses_plain_http() -> None:
    with pytest.raises(ListError, match="non-HTTPS"):
        http_get("http://example.invalid/list.pdf")


AWS_LIST = AwsList(b"", date(2026, 12, 2), "a" * 64)


@pytest.mark.parametrize(
    ("rules", "expected"),
    [
        ({"source_version": "2026-12-02", "source_sha256": "a" * 64}, False),
        ({"source_version": "2026-12-02"}, False),  # made before the hash existed: only the date can be compared
        ({"source_version": "2026-10-26", "source_sha256": "a" * 64}, True),
        ({"source_version": "2026-12-02", "source_sha256": "b" * 64}, True),  # silent edit, same date
    ],
)
def test_changed(rules: dict[str, str], expected: bool) -> None:
    assert changed(rules, AWS_LIST) is expected
