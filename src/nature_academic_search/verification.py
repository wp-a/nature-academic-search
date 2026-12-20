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
_RETRACTION_TITLE_PREFIX = re.compile(
    r"^\s*(?:\[retracted\]|retracted(?:\s+article|\s+paper)?\s*:)\s*",
    flags=re.IGNORECASE,
)
_RETRACTION_PUB_TYPE_TOKENS = ("retracted publication", "retraction of publication")
_APOSTROPHES = str.maketrans({"'": "", "\u2019": "", "\u2018": "", "`": ""})
_JOURNAL_STOPWORDS = frozenset(
    {
        "of",
        "the",
        "and",
        "in",
        "for",
        "on",
        "at",
        "to",
        "by",
        "a",
        "an",
        "de",
        "la",
        "du",
        "des",
        "et",
        "fur",
        "und",
    }
)
_JOURNAL_ACRONYMS: dict[str, tuple[str, ...]] = {
    "nejm": ("new", "england", "journal", "medicine"),
    "pnas": ("proceedings", "national", "academy", "sciences"),
    "jama": ("journal", "american", "medical", "association"),
    "bmj": ("british", "medical", "journal"),
    "jamia": ("journal", "american", "medical", "informatics", "association"),
    "jmlr": ("journal", "machine", "learning", "research"),
    "mmwr": ("morbidity", "mortality", "weekly", "report"),
}
_SHORT_JOURNAL_ABBREVS: dict[str, frozenset[str]] = {
    "j": frozenset({"journal"}),
    "n": frozenset({"new"}),
    "c": frozenset({"communications"}),
    "r": frozenset({"royal", "reviews", "review"}),
    "z": frozenset({"zeitschrift"}),
    "am": frozenset({"american"}),
    "br": frozenset({"british"}),
    "sc": frozenset({"science", "sciences"}),
    "zh": frozenset({"zhonghua"}),
}
_IRREGULAR_JOURNAL_ABBREVS: dict[str, frozenset[str]] = {
    "natl": frozenset({"national"}),
    "intl": frozenset({"international"}),
    "pediatr": frozenset({"pediatrics", "paediatrics", "pediatric", "paediatric"}),
    "paediatr": frozenset({"pediatrics", "paediatrics", "pediatric", "paediatric"}),
    "orthop": frozenset({"orthopaedics", "orthopedics", "orthopaedic", "orthopedic"}),
    "gynecol": frozenset({"gynecology", "gynaecology"}),
    "gynaecol": frozenset({"gynecology", "gynaecology"}),
    "anesth": frozenset({"anesthesiology", "anaesthesiology", "anesthesia", "anaesthesia"}),
    "anaesth": frozenset({"anesthesiology", "anaesthesiology", "anesthesia", "anaesthesia"}),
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
    is_retracted, retraction_details = (
        _retraction_status(actual) if entity_type == "publication" else (False, [])
    )
    if "mismatch" in statuses:
        status = "mismatch"
    elif is_retracted:
        status = "retracted"
    elif not fields or statuses & {"missing", "uncheckable"}:
        status = "manual_needed"
    else:
        status = "verified"

    payload: dict[str, Any] = {
        "status": status,
        "fields": fields,
        "method": "identifier_lookup",
    }
    if is_retracted:
        payload["retracted"] = True
        if retraction_details:
            payload["retraction_details"] = retraction_details
    return payload


def _values_match(field: str, expected: Any, actual: Any) -> bool:
    if field == "authors":
        return _authors_match(expected, actual)
    if field == "year":
        return _year_value(expected) == _year_value(actual)
    if field in _IDENTIFIER_FIELDS:
        return _canonical_identifier(field, expected) == _canonical_identifier(field, actual)
    if field == "title":
        return _titles_match(expected, actual)
    if field == "journal":
        return _journals_match(expected, actual)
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
    text = text.translate(_APOSTROPHES).replace("&", " and ")
    cleaned = "".join(char if char.isalnum() else " " for char in text)
    return " ".join(cleaned.split())


def _retraction_status(actual: Mapping[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    raw_details = actual.get("retraction_details")
    details = (
        [dict(item) for item in raw_details if isinstance(item, Mapping)]
        if isinstance(raw_details, Sequence) and not isinstance(raw_details, (str, bytes))
        else []
    )
    pub_type = str(actual.get("publication_type") or "").casefold()
    title = str(actual.get("title") or "")
    is_retracted = (
        bool(actual.get("is_retracted"))
        or bool(details)
        or any(token in pub_type for token in _RETRACTION_PUB_TYPE_TOKENS)
        or bool(_RETRACTION_TITLE_PREFIX.search(title))
    )
    return is_retracted, details


def _titles_match(expected: Any, actual: Any) -> bool:
    exp_raw = str(expected or "")
    act_raw = str(actual or "")
    if not _RETRACTION_TITLE_PREFIX.search(exp_raw):
        act_raw = _RETRACTION_TITLE_PREFIX.sub("", act_raw, count=1)
    exp_norm = _normalize_text(exp_raw)
    act_norm = _normalize_text(act_raw)
    if not exp_norm or not act_norm:
        return False
    if exp_norm == act_norm:
        return True
    return _tokens_match_with_compounds(exp_norm.split(), act_norm.split())


def _tokens_match_with_compounds(left: list[str], right: list[str]) -> bool:
    """Allow hyphenated/open vs closed compounds (e.g. 'fine-tuning' vs 'finetuning')."""
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        if left[i] == right[j]:
            i += 1
            j += 1
        elif i + 1 < len(left) and left[i] + left[i + 1] == right[j]:
            i += 2
            j += 1
        elif j + 1 < len(right) and left[i] == right[j] + right[j + 1]:
            i += 1
            j += 2
        else:
            return False
    return i == len(left) and j == len(right)


def _journals_match(expected: Any, actual: Any) -> bool:
    exp_norm = _normalize_text(expected)
    act_norm = _normalize_text(actual)
    if not exp_norm or not act_norm:
        return False
    if exp_norm == act_norm:
        return True
    exp_tokens = _journal_content_tokens(exp_norm)
    act_tokens = _journal_content_tokens(act_norm)
    if not exp_tokens or not act_tokens:
        return False
    if exp_tokens == act_tokens:
        return True
    if len(exp_tokens) != len(act_tokens) or len(exp_tokens) < 2:
        return False
    return all(
        _journal_word_matches(exp_tok, act_tok)
        for exp_tok, act_tok in zip(exp_tokens, act_tokens)
    )


def _journal_content_tokens(normalized: str) -> list[str]:
    raw_tokens = normalized.split()
    if len(raw_tokens) == 1 and raw_tokens[0] in _JOURNAL_ACRONYMS:
        return list(_JOURNAL_ACRONYMS[raw_tokens[0]])
    # Strip trailing USA suffix on PNAS variants before stopword filtering removes "a".
    pnas_suffixes = (
        ["u", "s", "a"],
        ["usa"],
        ["of", "the", "united", "states", "of", "america"],
        ["united", "states", "of", "america"],
    )
    for suffix in pnas_suffixes:
        if len(raw_tokens) > len(suffix) + 2 and raw_tokens[-len(suffix) :] == suffix:
            head = raw_tokens[: -len(suffix)]
            if head[0].startswith("proc"):
                raw_tokens = head
                break
    return [tok for tok in raw_tokens if tok not in _JOURNAL_STOPWORDS]


def _journal_word_matches(left: str, right: str) -> bool:
    if left == right:
        return True
    return _is_iso4_word_abbrev(left, right) or _is_iso4_word_abbrev(right, left)


def _is_iso4_word_abbrev(short: str, full: str) -> bool:
    if len(short) >= len(full):
        return False
    if short in _IRREGULAR_JOURNAL_ABBREVS and full in _IRREGULAR_JOURNAL_ABBREVS[short]:
        return True
    if len(short) >= 3 and full.startswith(short):
        return True
    return full in _SHORT_JOURNAL_ABBREVS.get(short, frozenset())
