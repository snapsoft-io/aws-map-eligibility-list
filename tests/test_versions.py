"""Release versions sort in publication order and the next one is derived from what is released."""

from __future__ import annotations

from datetime import date

import pytest

from eligibility_list.versions import next_version, parse


def test_versions_sort_in_publication_order() -> None:
    published = ["2026-10-26", "2026-12-02", "2026-12-02.1", "2026-12-02.2", "2026-12-02.10", "2027-01-05"]
    shuffled = ["2026-12-02.10", "2027-01-05", "2026-12-02", "2026-12-02.2", "2026-10-26", "2026-12-02.1"]
    assert sorted(shuffled, key=parse) == published


def test_parse_returns_the_list_date_and_revision() -> None:
    assert parse("2026-12-02.3") == (date(2026, 12, 2), 3)
    assert parse("2026-12-02") == (date(2026, 12, 2), 0)


@pytest.mark.parametrize("bad", ["v2026-12-02", "2026-12-02.0", "2026-12-02.01", "2026-12-2", "2026-02-30", ""])
def test_parse_rejects_anything_else(bad: str) -> None:
    with pytest.raises(ValueError):
        parse(bad)


def test_next_version_for_a_new_list_is_its_date() -> None:
    assert next_version("2026-12-02", ["2026-10-26", "2026-11-19"]) == "2026-12-02"


def test_next_version_for_a_released_list_adds_a_revision() -> None:
    assert next_version("2026-12-02", ["2026-10-26", "2026-12-02"]) == "2026-12-02.1"
    assert next_version("2026-12-02", ["2026-12-02", "2026-12-02.1", "2026-12-02.9"]) == "2026-12-02.10"
