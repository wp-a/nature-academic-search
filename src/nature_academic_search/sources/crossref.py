"""CrossRef data source for academic search."""

import html
import re
import time
from datetime import date
from urllib.parse import quote

import requests

from .. import __version__
from ..config import get_config
from ..errors import DataSourceError

CROSSREF_API = "https://api.crossref.org"
_RETRYABLE_STATUSES = {429, 502, 503, 504}
_RETRACTION_UPDATE_TYPES = frozenset({"retraction", "withdrawal", "removal"})
_RETRACTION_TITLE_RE = re.compile(
    r"^\s*(?:\[retracted\]|retracted(?:\s+article|\s+paper)?\s*:)",
    flags=re.IGNORECASE,
)


class CrossRefSource:
    """CrossRef API wrapper with unified result format."""

    SOURCE_NAME = "crossref"
    RELATION_CAPABILITIES = frozenset({"references"})

    def __init__(self):
        config = get_config()
        mailto = config.crossref_mailto
        ua = (
            f"nature-academic-search/{__version__} "
            "(+https://github.com/wp-a/nature-academic-search"
        )
        ua += f"; mailto:{mailto})" if mailto else ")"
        self._headers = {
            "User-Agent": ua,
        }
        self._timeout = config.crossref_timeout

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        rows: int = 5,
        filter_type: str | None = None,
        *,
        date_from: str | None = None,
        date_to: str | None = None,
        author: str | None = None,
        document_type: list[str] | None = None,
    ) -> dict:
        """Search CrossRef works.

        Args:
            query: Keywords, author name, title, DOI prefix, etc.
            rows: Number of results (max 50).
            filter_type: Optional work type filter, e.g. "journal-article".

        Returns:
            {"total": int, "results": [unified_result, ...]}
        """
        params: dict = {"query": query, "rows": min(rows, 50)}
        filter_parts: list[str] = []
        selected_type = filter_type or (document_type[0] if document_type else None)
        if selected_type:
            filter_parts.append(f"type:{selected_type}")
        if date_from:
            filter_parts.append(f"from-pub-date:{date_from}")
        if date_to:
            filter_parts.append(f"until-pub-date:{date_to}")
        if filter_parts:
            params["filter"] = ",".join(filter_parts)
        if author:
            params["query.author"] = author

        data = self._request("/works", params=params)
        items = data.get("items", [])
        total = data.get("total-results", 0)

        results = [self._normalize_search_item(item) for item in items]
        return {"total": total, "results": results}

    def get_by_doi(self, doi: str) -> dict:
        """Get detailed metadata for a single work by DOI.

        Args:
            doi: Digital Object Identifier (e.g. "10.1038/nature12373").

        Returns:
            Unified result dict with extra fields (abstract, volume, etc.).
        """
        data = self._request(f"/works/{quote(doi, safe='/')}")
        return self._normalize_detail_item(data)

    def get_citation(self, doi: str, style: str = "apa") -> str:
        """Return a formatted citation string via CrossRef content negotiation.

        Args:
            doi: Digital Object Identifier.
            style: Citation style (apa, nature, vancouver, ieee, etc.).

        Returns:
            Formatted citation string.
        """
        url = f"{CROSSREF_API}/works/{quote(doi, safe='/')}/transform"
        headers = {
            **self._headers,
            "Accept": f"text/x-bibliography; style={style}",
        }
        resp = self._get_with_retry(
            url,
            headers=headers,
            error_prefix=f"Network error fetching citation for {doi}",
        )

        if resp.status_code == 404:
            return f"Citation not available for DOI: {doi}"
        if resp.status_code == 406:
            raise DataSourceError(
                self.SOURCE_NAME,
                f"Unsupported citation style: {style}",
            )

        try:
            resp.raise_for_status()
        except requests.HTTPError as exc:
            raise DataSourceError(
                self.SOURCE_NAME,
                f"HTTP {resp.status_code} fetching citation for {doi}",
                original_error=exc,
            ) from exc

        return resp.text.strip()

    def get_citation_relations(
        self, identifier: str, relation: str = "both", rows: int = 20
    ) -> dict[str, list[dict]]:
        """Return references recorded in Crossref metadata.

        Crossref exposes outgoing references on a work, but does not provide a
        portable incoming-citations endpoint.  The latter is intentionally
        returned as an empty list; the graph coordinator records the source
        capability separately.
        """
        result: dict[str, list[dict]] = {"references": [], "cited_by": []}
        if relation not in {"references", "both"}:
            return result
        doi = _normalize_doi(identifier)
        if not doi:
            raise DataSourceError(self.SOURCE_NAME, f"Invalid DOI: {identifier}")
        payload = self._request(f"/works/{quote(doi, safe='/')}")
        references = payload.get("reference") if isinstance(payload, dict) else []
        if not isinstance(references, list):
            return result
        result["references"] = [
            _normalize_reference(item)
            for item in references[: max(1, min(rows, 100))]
            if isinstance(item, dict)
        ]
        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _request(self, path: str, params: dict | None = None) -> dict:
        """Issue GET to CrossRef API with bounded retry and return ``message``."""
        url = f"{CROSSREF_API}{path}"
        resp = self._get_with_retry(
            url,
            params=params,
            headers=self._headers,
            error_prefix=f"Network error calling {url}",
        )
        try:
            resp.raise_for_status()
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "?"
            raise DataSourceError(
                self.SOURCE_NAME,
                f"HTTP {status} from {url}",
                original_error=exc,
            ) from exc

        return resp.json().get("message", {})

    def _get_with_retry(
        self,
        url: str,
        *,
        params: dict | None = None,
        headers: dict | None = None,
        error_prefix: str,
        max_retries: int = 2,
    ) -> requests.Response:
        for attempt in range(max_retries + 1):
            try:
                resp = requests.get(
                    url, params=params, headers=headers, timeout=self._timeout
                )
            except requests.Timeout as exc:
                if attempt < max_retries:
                    time.sleep(min(float(2**attempt), 10.0))
                    continue
                raise DataSourceError(
                    self.SOURCE_NAME,
                    f"{error_prefix}: {exc}",
                    original_error=exc,
                ) from exc
            except requests.RequestException as exc:
                raise DataSourceError(
                    self.SOURCE_NAME,
                    f"{error_prefix}: {exc}",
                    original_error=exc,
                ) from exc
            if resp.status_code in _RETRYABLE_STATUSES and attempt < max_retries:
                time.sleep(min(float(2**attempt), 10.0))
                continue
            return resp
        raise AssertionError("CrossRef retry loop exited unexpectedly")

    # ------------------------------------------------------------------
    # Normalization
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_authors(author_list: list[dict], limit: int = 0) -> list[str]:
        """Convert CrossRef author entries to ``["Given Family", ...]`` list.

        Args:
            author_list: Raw ``author`` array from CrossRef.
            limit: Max authors to include; 0 = all.
        """
        subset = author_list[:limit] if limit else author_list
        names = [
            f"{a.get('given', '')} {a.get('family', '')}".strip()
            for a in subset
        ]
        if limit and len(author_list) > limit:
            names.append("et al.")
        return names

    @staticmethod
    def _extract_date(item: dict, keys: tuple[str, ...]) -> str | None:
        """Return an ISO date at the precision reported by Crossref."""
        for key in keys:
            parts = (item.get(key) or {}).get("date-parts") or []
            if not parts or not parts[0] or parts[0][0] is None:
                continue
            values = parts[0][:3]
            precision = next((i for i, value in enumerate(values) if value is None), len(values))
            try:
                year, month, day = (values[:precision] + [1, 1])[:3]
                return date(year, month, day).isoformat()[: (4, 7, 10)[precision - 1]]
            except (TypeError, ValueError):
                continue
        return None

    def _normalize_search_item(self, item: dict) -> dict:
        """Map a CrossRef work item to the unified search result format."""
        publication_date = self._extract_date(
            item, ("published", "issued", "published-print", "published-online")
        )
        # Keep the citation year precedence separate from the publication date used in search.
        citation_date = self._extract_date(
            item, ("published-print", "published-online", "created")
        ) or publication_date
        record = {
            "title": _clean_markup((item.get("title") or [""])[0]),
            "authors": self._extract_authors(item.get("author", []), limit=5),
            "year": int(citation_date[:4]) if citation_date else None,
            "doi": item.get("DOI"),
            "journal": _clean_markup((item.get("container-title") or [""])[0]),
            "language": item.get("language") or "",
            "document_type": item.get("type") or "",
            "source": self.SOURCE_NAME,
            "citation_count": item.get("is-referenced-by-count", 0),
        }
        if publication_date:
            record["publication_date"] = publication_date
        is_retracted, retraction_details = _extract_retraction_info(
            item, record["title"]
        )
        if is_retracted:
            record["is_retracted"] = True
            if retraction_details:
                record["retraction_details"] = retraction_details
        return record

    def _normalize_detail_item(self, item: dict) -> dict:
        """Map a CrossRef work item to the unified detail result format."""
        base = self._normalize_search_item(item)
        base.update({
            "authors": self._extract_authors(item.get("author", [])),
            "abstract": _clean_markup(item.get("abstract", ""), strip_heading=True),
            "volume": item.get("volume", ""),
            "issue": item.get("issue", ""),
            "pages": item.get("page", ""),
            "publisher": item.get("publisher", ""),
            "type": item.get("type"),
            "references_count": item.get("references-count", 0),
            "url": item.get("URL"),
        })
        return base


def _clean_markup(value: object, *, strip_heading: bool = False) -> str:
    """Strip JATS/HTML tags and decode entities returned by Crossref."""
    text = str(value or "")
    if not text:
        return ""
    if strip_heading:
        text = re.sub(
            r"^\s*<(?:jats:)?title[^>]*>\s*abstract\s*:?\s*</(?:jats:)?title>\s*",
            "",
            text,
            flags=re.IGNORECASE,
        )
    # Remove inline formatting tags without introducing spaces inside words
    text = re.sub(
        r"</?(?:i|b|u|em|strong|sub|sup|scp|jats:(?:italic|bold|underline|scp|sub|sup))\b[^>]*>",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"<[^>]+>", " ", text)
    return " ".join(html.unescape(text).split())


def _normalize_doi(value: str) -> str:
    normalized = str(value or "").strip().lower()
    normalized = normalized.removeprefix("doi:").strip()
    if normalized.startswith(("https://doi.org/", "http://doi.org/")):
        normalized = normalized.split("doi.org/", 1)[1]
    return normalized.rstrip(". ")


def _extract_retraction_info(
    item: dict, title: str
) -> tuple[bool, list[dict[str, str]]]:
    """Detect CrossRef / Retraction Watch retraction signals on a work item."""
    details: list[dict[str, str]] = []

    for entry in item.get("updated-by") or []:
        if not isinstance(entry, dict):
            continue
        update_type = str(entry.get("type") or "").strip().casefold()
        if update_type in _RETRACTION_UPDATE_TYPES:
            notice: dict[str, str] = {"type": update_type}
            notice_doi = _normalize_doi(str(entry.get("DOI") or entry.get("doi") or ""))
            if notice_doi:
                notice["notice_doi"] = notice_doi
            if entry.get("source"):
                notice["source"] = str(entry["source"])
            if notice not in details:
                details.append(notice)

    relations = item.get("relation")
    if isinstance(relations, dict):
        for entry in relations.get("is-retracted-by") or []:
            if not isinstance(entry, dict):
                continue
            raw_id = str(entry.get("id") or "").strip()
            id_type = str(entry.get("id-type") or "").strip().casefold()
            notice = {"type": "retraction"}
            if raw_id:
                key = "notice_doi" if id_type == "doi" else "notice_id"
                notice[key] = _normalize_doi(raw_id) if id_type == "doi" else raw_id
            if notice not in details:
                details.append(notice)

    for entry in item.get("update-to") or []:
        if not isinstance(entry, dict):
            continue
        update_type = str(entry.get("type") or "").strip().casefold()
        if update_type in _RETRACTION_UPDATE_TYPES:
            notice = {"type": f"{update_type}_notice"}
            target_doi = _normalize_doi(str(entry.get("DOI") or entry.get("doi") or ""))
            if target_doi:
                notice["target_doi"] = target_doi
            if notice not in details:
                details.append(notice)

    is_retracted = bool(details) or bool(_RETRACTION_TITLE_RE.search(title or ""))
    return is_retracted, details


def _normalize_reference(item: dict) -> dict:
    doi = _normalize_doi(str(item.get("DOI") or item.get("doi") or ""))
    title = item.get("article-title") or item.get("article_title") or item.get("unstructured") or ""
    authors = []
    author = item.get("author")
    if author:
        authors = [str(author).strip()]
    year = item.get("year")
    try:
        year = int(year) if year not in (None, "") else None
    except (TypeError, ValueError):
        year = None
    source_url = f"https://doi.org/{doi}" if doi else ""
    source_id = doi or str(title).strip()
    return {
        "entity_type": "publication",
        "title": str(title).strip(),
        "authors": authors,
        "year": year,
        "journal": str(item.get("journal-title") or item.get("journal_title") or ""),
        "doi": doi,
            "source": CrossRefSource.SOURCE_NAME,
        "source_id": source_id,
        "source_url": source_url,
        "source_records": [
            {
                "source": CrossRefSource.SOURCE_NAME,
                "source_id": source_id,
                "source_url": source_url,
            }
        ],
    }
