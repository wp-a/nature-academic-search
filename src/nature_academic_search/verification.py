"""Field-level comparison for identifier-resolved research records."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

_PUBLICATION_FIELDS = {
    "title",
    "authors",
    "year",
    "journal",
    "doi",
    "pmid",
    "pmcid",
    "arxiv_id",
    "openalex_id",
    "semantic_scholar_id",
}
_TRIAL_FIELDS = {
    "nct_id",
    "title",
    "status",
    "sponsor",
    "start_date",
    "completion_date",
}
_FIELD_ALIASES = {"status": "overall_status"}
_IDENTIFIER_FIELDS = {
    "doi",
    "pmid",
    "pmcid",
    "arxiv_id",
    "openalex_id",
    "semantic_scholar_id",
    "nct_id",
}


def verify_record(
    expected: Mapping[str, Any],
    actual: Mapping[str, Any] | None,
) -> dict[str, Any]:
    """Compare caller-provided metadata with a resolved source record."""
    if actual is None:
        return {
            "status": "not_found",
            "fields": {},
            "method": "identifier_lookup",
        }

    entity_type = str(actual.get("entity_type") or "publication")
    allowed_fields = _TRIAL_FIELDS if entity_type == "trial" else _PUBLICATION_FIELDS
    fields: dict[str, dict[str, Any]] = {}

    for expected_field, expected_value in expected.items():
        if expected_field in {"entity_type", "record_id"} or expected_value in (
            None,
            "",
            [],
            {},
        ):
            continue
        if expected_field not in allowed_fields:
            fields[expected_field] = {"status": "uncheckable"}
            continue

        actual_field = _FIELD_ALIASES.get(expected_field, expected_field)
        actual_value = actual.get(actual_field)
        if actual_value in (None, "", [], {}):
            fields[expected_field] = {"status": "missing"}
            continue

        if _values_match(expected_field, expected_value, actual_value):
            fields[expected_field] = {"status": "match"}
        else:
            fields[expected_field] = {
                "status": "mismatch",
                "expected": expected_value,
                "actual": actual_value,
            }

    statuses = {field["status"] for field in fields.values()}
    if "mismatch" in statuses:
        status = "mismatch"
    elif not fields or statuses & {"missing", "uncheckable"}:
        status = "manual_needed"
    else:
        status = "verified"

    return {
        "status": status,
        "fields": fields,
        "method": "identifier_lookup",
    }


def _values_match(field: str, expected: Any, actual: Any) -> bool:
    if field == "authors":
        return _authors_match(expected, actual)
    if field == "year":
        return _year_value(expected) == _year_value(actual)
    if field in _IDENTIFIER_FIELDS:
        return _canonical_identifier(field, expected) == _canonical_identifier(field, actual)
    return _normalize_text(expected) == _normalize_text(actual)


def _authors_match(expected: Any, actual: Any) -> bool:
    expected_items = _raw_author_items(expected)
    actual_items = _raw_author_items(actual)
    if not expected_items or not actual_items or len(expected_items) > len(actual_items):
        return False
    return all(
        _single_author_matches(exp_item, act_item)
        for exp_item, act_item in zip(expected_items, actual_items[: len(expected_items)])
    )


def _raw_author_items(value: Any) -> list[Any]:
    values = (
        list(value)
        if isinstance(value, Sequence) and not isinstance(value, (str, bytes))
        else [value]
    )
    cleaned: list[Any] = []
    for item in values:
        if isinstance(item, str):
            stripped = re.sub(r"(?:,?\s+|^)et\s+al\.?$", "", item.strip(), flags=re.IGNORECASE)
            if not _author_tokens(stripped):
                continue
            cleaned.append(stripped)
        elif isinstance(item, Mapping):
            if any(item.get(k) for k in ("name", "full_name", "family", "given")):
                cleaned.append(item)
        elif _author_tokens(item):
            cleaned.append(item)
    return cleaned


def _single_author_matches(expected: Any, actual: Any) -> bool:
    exp_comma, exp_tokens = _extract_author_parts(expected)
    act_comma, act_tokens = _extract_author_parts(actual)
    if not exp_tokens or not act_tokens:
        return False
    if exp_tokens == act_tokens:
        return True

    # Surname-only expectation (e.g. "LeCun" from "LeCun et al.") matches full surname.
    if len(exp_tokens) == 1 and exp_comma is None:
        surname_token = exp_tokens[0]
        if len(surname_token) < 2:
            return False
        if act_comma is not None:
            return surname_token == " ".join(act_comma[0]) or surname_token in act_comma[0]
        candidates = {act_tokens[-1]}
        if len(act_tokens[-1]) == 1 or len(act_tokens) >= 2:
            candidates.add(act_tokens[0])
        return surname_token in candidates

    exp_forms = _candidate_name_forms(exp_comma, exp_tokens, allow_reversed=True)
    act_forms = _candidate_name_forms(act_comma, act_tokens, allow_reversed=True)
    for idx_e, (exp_family, exp_given) in enumerate(exp_forms):
        for idx_a, (act_family, act_given) in enumerate(act_forms):
            # Prevent reversing BOTH un-comma'd strings simultaneously
            # (e.g. "Yann S." vs "Yann Sullivan" treating "Yann" as family).
            if idx_e > 0 and idx_a > 0:
                continue
            if exp_family == act_family and _given_tokens_match(exp_given, act_given):
                return True
    return False


def _extract_author_parts(
    item: Any,
) -> tuple[tuple[list[str], list[str]] | None, list[str]]:
    if isinstance(item, Mapping):
        family = _author_tokens(item.get("family") or "")
        given = _author_tokens(item.get("given") or "")
        if family:
            return (family, given), [*given, *family]
        raw = str(item.get("name") or item.get("full_name") or "")
    else:
        raw = str(item or "")
    if "," in raw:
        family_part, given_part = raw.split(",", 1)
        family = _author_tokens(family_part)
        given = _author_tokens(given_part)
        if family:
            return (family, given), [*given, *family]
    return None, _author_tokens(raw)


def _candidate_name_forms(
    comma_parts: tuple[list[str], list[str]] | None,
    tokens: list[str],
    *,
    allow_reversed: bool,
) -> list[tuple[str, list[str]]]:
    if comma_parts is not None:
        family, given = comma_parts
        return [(" ".join(family), given)]
    if len(tokens) == 1:
        return [(tokens[0], [])]
    forms: list[tuple[str, list[str]]] = [(tokens[-1], tokens[:-1])]
    if allow_reversed:
        forms.append((tokens[0], tokens[1:]))
    return forms


def _given_tokens_match(expected_given: list[str], actual_given: list[str]) -> bool:
    if not expected_given or not actual_given:
        return not expected_given and not actual_given
    limit = min(len(expected_given), len(actual_given))
    for exp_tok, act_tok in zip(expected_given[:limit], actual_given[:limit]):
        if exp_tok == act_tok:
            continue
        if len(exp_tok) == 1 and act_tok.startswith(exp_tok):
            continue
        if len(act_tok) == 1 and exp_tok.startswith(act_tok):
            continue
        return False
    return True


def _author_tokens(value: Any) -> list[str]:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    cleaned = "".join(char if char.isalnum() else " " for char in text)
    return cleaned.split()


def _year_value(value: Any) -> int | None:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _canonical_identifier(field: str, value: Any) -> str:
    normalized = str(value or "").strip()
    if field == "doi":
        normalized = re.sub(
            r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)",
            "",
            normalized,
            flags=re.IGNORECASE,
        )
        return normalized.rstrip(". ").casefold()
    if field == "pmid":
        return re.sub(r"^pmid:\s*", "", normalized, flags=re.IGNORECASE)
    if field == "pmcid":
        return re.sub(r"^pmcid:\s*", "", normalized, flags=re.IGNORECASE).upper()
    if field == "arxiv_id":
        normalized = re.sub(
            r"^(?:arxiv:\s*|https?://arxiv\.org/(?:abs|pdf)/)",
            "",
            normalized,
            flags=re.IGNORECASE,
        )
        normalized = re.sub(r"v\d+$", "", normalized.removesuffix(".pdf"), flags=re.IGNORECASE)
        return normalized.casefold() if "/" in normalized else normalized
    if field == "openalex_id":
        normalized = re.sub(r"^https?://openalex\.org/", "", normalized, flags=re.IGNORECASE)
        return normalized.upper()
    if field == "nct_id":
        return normalized.upper()
    return normalized


def _normalize_text(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    return "".join(char for char in text if char.isalnum() or char.isspace()).strip()
