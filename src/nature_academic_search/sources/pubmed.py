"""PubMed data source via NCBI E-utilities API."""

from __future__ import annotations

import re
import threading
import time
import xml.etree.ElementTree as ET
from collections.abc import Sequence
from typing import Any

import requests

from .. import __version__
from ..config import get_config
from ..errors import DataSourceError
from ..logging import setup_logging

logger = setup_logging()

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
SOURCE_NAME = "pubmed"
_RETRYABLE_STATUSES = {429, 502, 503, 504}
_RETRACTION_PUB_TYPES = frozenset({"retracted publication", "retraction of publication"})
_RETRACTION_REF_TYPES = frozenset({"RetractionIn", "RetractionOf"})
_RETRACTION_TITLE_RE = re.compile(
    r"^\s*(?:\[retracted\]|retracted(?:\s+article|\s+paper)?\s*:)",
    flags=re.IGNORECASE,
)
_USER_AGENT = (
    f"nature-academic-search/{__version__} "
    "(+https://github.com/wp-a/nature-academic-search)"
)

# Rate limit: 3 req/s without key, 10 req/s with key
_REQ_INTERVAL_WITH_KEY = 0.11
_REQ_INTERVAL_WITHOUT_KEY = 0.35

_last_request_ts: float = 0.0
_THROTTLE_LOCK = threading.Lock()


def _throttle(api_key: str) -> None:
    """Enforce NCBI rate limits safely across concurrent worker threads."""
    global _last_request_ts
    interval = _REQ_INTERVAL_WITH_KEY if api_key else _REQ_INTERVAL_WITHOUT_KEY
    with _THROTTLE_LOCK:
        now = time.monotonic()
        elapsed = now - _last_request_ts
        wait = interval - elapsed if elapsed < interval else 0.0
        _last_request_ts = now + wait
    if wait > 0:
        time.sleep(wait)


def _get(
    endpoint: str,
    params: dict[str, Any],
    timeout: int = 30,
    max_retries: int = 2,
) -> requests.Response:
    """Send GET request to NCBI E-utilities with throttling, retries, and error handling."""
    cfg = get_config()
    api_key = cfg.pubmed_api_key

    merged = dict(params)
    if cfg.pubmed_email:
        merged["email"] = cfg.pubmed_email
    if api_key:
        merged["api_key"] = api_key

    url = BASE_URL + endpoint
    headers = {"User-Agent": _USER_AGENT}
    for attempt in range(max_retries + 1):
        _throttle(api_key)
        try:
            resp = requests.get(url, params=merged, headers=headers, timeout=timeout)
            if resp.status_code in _RETRYABLE_STATUSES and attempt < max_retries:
                time.sleep(min(float(2**attempt), 10.0))
                continue
            resp.raise_for_status()
            return resp
        except requests.Timeout as exc:
            if attempt < max_retries:
                time.sleep(min(float(2**attempt), 10.0))
                continue
            raise DataSourceError(SOURCE_NAME, f"Request timed out: {url}", exc) from exc
        except requests.HTTPError as exc:
            status = exc.response.status_code if exc.response is not None else "?"
            raise DataSourceError(
                SOURCE_NAME, f"HTTP {status} from {url}", exc
            ) from exc
        except requests.RequestException as exc:
            if attempt < max_retries:
                time.sleep(min(float(2**attempt), 10.0))
                continue
            raise DataSourceError(
                SOURCE_NAME,
                f"Request failed ({type(exc).__name__}): {url}",
                exc,
            ) from exc

    raise AssertionError("PubMed retry loop exited unexpectedly")


def _parse_article(article: ET.Element) -> dict[str, Any]:
    """Parse a single PubmedArticle XML element into the unified result dict."""
    citation = article.find("MedlineCitation")
    if citation is None:
        raise DataSourceError(SOURCE_NAME, "Missing MedlineCitation in article XML")

    pmid_el = citation.find("PMID")
    pmid = pmid_el.text.strip() if pmid_el is not None and pmid_el.text else ""

    art = citation.find("Article")
    if art is None:
        raise DataSourceError(SOURCE_NAME, f"Missing Article for PMID {pmid}")

    # Title
    title_el = art.find("ArticleTitle")
    title = title_el.text.strip() if title_el is not None and title_el.text else ""

    # Authors
    authors: list[str] = []
    author_list = art.find("AuthorList")
    if author_list is not None:
        for author in author_list.findall("Author"):
            last = author.find("LastName")
            fore = author.find("ForeName")
            if last is not None and last.text:
                name = last.text.strip()
                if fore is not None and fore.text:
                    name = f"{name} {fore.text.strip()}"
                authors.append(name)
            elif (collective := author.find("CollectiveName")) is not None and collective.text:
                authors.append(collective.text.strip())

    # Abstract
    abstract_parts: list[str] = []
    abstract_el = art.find("Abstract")
    if abstract_el is not None:
        for text_el in abstract_el.findall("AbstractText"):
            label = text_el.get("Label", "")
            content = "".join(text_el.itertext()).strip()
            if label and content:
                abstract_parts.append(f"{label}: {content}")
            elif content:
                abstract_parts.append(content)
    abstract = " ".join(abstract_parts)

    language_el = art.find("Language")
    language = (
        language_el.text.strip().casefold()
        if language_el is not None and language_el.text
        else ""
    )
    publication_types = [
        el.text.strip()
        for el in art.findall("PublicationTypeList/PublicationType")
        if el.text
    ]

    # Journal
    journal_el = art.find("Journal")
    journal = ""
    year = None
    if journal_el is not None:
        title_el = journal_el.find("Title")
        if title_el is not None and title_el.text:
            journal = title_el.text.strip()
        # Year from JournalIssue/PubDate
        issue = journal_el.find("JournalIssue")
        if issue is not None:
            pub_date = issue.find("PubDate")
            if pub_date is not None:
                year_el = pub_date.find("Year")
                if year_el is not None and year_el.text:
                    try:
                        year = int(year_el.text.strip())
                    except ValueError:
                        pass
                if year is None:
                    medline_date = pub_date.find("MedlineDate")
                    if medline_date is not None and medline_date.text:
                        # Extract first 4-digit year from string like "2024 Jan-Feb"
                        m = re.search(r"\d{4}", medline_date.text)
                        if m:
                            year = int(m.group())

    # DOI
    doi = ""
    for eloi in art.findall("ELocationID"):
        if eloi.get("EIdType") == "doi" and eloi.text:
            doi = eloi.text.strip()
            break

    is_retracted, retraction_details = _extract_pubmed_retraction(
        citation, publication_types, title
    )

    record: dict[str, Any] = {
        "title": title,
        "authors": authors,
        "year": year,
        "pmid": pmid,
        "doi": doi,
        "journal": journal,
        "abstract": abstract,
        "language": language,
        "publication_type": "; ".join(publication_types),
        "source": SOURCE_NAME,
    }
    if is_retracted:
        record["is_retracted"] = True
        if retraction_details:
            record["retraction_details"] = retraction_details
    return record


def _extract_pubmed_retraction(
    citation: ET.Element,
    publication_types: Sequence[str],
    title: str,
) -> tuple[bool, list[dict[str, str]]]:
    """Extract PubMed retraction indicators from PublicationType and CommentsCorrections."""
    details: list[dict[str, str]] = []
    has_retracted_type = any(
        pub_type.strip().casefold() in _RETRACTION_PUB_TYPES
        for pub_type in publication_types
    )
    for item in citation.findall("CommentsCorrectionsList/CommentsCorrections"):
        ref_type = (item.get("RefType") or "").strip()
        if ref_type not in _RETRACTION_REF_TYPES:
            continue
        notice: dict[str, str] = {
            "type": "retraction" if ref_type == "RetractionIn" else "retraction_notice"
        }
        ref_pmid = (item.findtext("PMID") or "").strip()
        ref_source = (item.findtext("RefSource") or "").strip()
        if ref_pmid:
            notice["pmid"] = ref_pmid
        if ref_source:
            notice["ref_source"] = ref_source
        if notice not in details:
            details.append(notice)

    is_retracted = (
        has_retracted_type
        or bool(details)
        or bool(_RETRACTION_TITLE_RE.search(title or ""))
    )
    return is_retracted, details


def _extract_elink_ids(payload: Any, linkname: str) -> list[str]:
    if not isinstance(payload, dict):
        raise DataSourceError(SOURCE_NAME, "Malformed ELink response")
    output: list[str] = []
    for linkset in payload.get("linksets") or []:
        if not isinstance(linkset, dict):
            continue
        for database in linkset.get("linksetdbs") or []:
            if not isinstance(database, dict) or database.get("linkname") != linkname:
                continue
            output.extend(
                str(value)
                for value in database.get("links") or []
                if str(value).isdigit()
            )
    return list(dict.fromkeys(output))


class PubMedSource:
    """PubMed data source providing search, fetch, and MeSH lookup."""

    RELATION_CAPABILITIES = frozenset({"references", "cited_by"})

    def search(
        self,
        query: str,
        rows: int = 5,
        sort: str = "relevance",
    ) -> dict[str, Any]:
        """Search PubMed and return structured results.

        Args:
            query: PubMed search query string.
            rows: Number of results to return.
            sort: Sort order -- "relevance" (Best Match) or "date".

        Returns:
            Dict with keys: total, query, results (list of unified result dicts).
        """
        if not query or not query.strip():
            raise DataSourceError(SOURCE_NAME, "Empty search query")

        cfg = get_config()
        if not cfg.pubmed_email:
            raise DataSourceError(
                SOURCE_NAME,
                "PubMed email not configured. Set PUBMED_EMAIL or "
                "[pubmed].email in config.toml",
            )

        rows = min(rows, cfg.max_rows)
        sort_param = "relevance" if sort == "relevance" else "pub_date"

        # Step 1: esearch to get WebEnv + query_key
        search_params: dict[str, Any] = {
            "db": "pubmed",
            "term": query.strip(),
            "retmax": rows,
            "usehistory": "y",
            "retmode": "xml",
            "sort": sort_param,
        }
        resp = _get("esearch.fcgi", search_params)
        root = ET.fromstring(resp.content)

        count_el = root.find("Count")
        total = int(count_el.text) if count_el is not None and count_el.text else 0

        web_env_el = root.find("WebEnv")
        query_key_el = root.find("QueryKey")

        if (
            web_env_el is None
            or query_key_el is None
            or not web_env_el.text
            or not query_key_el.text
        ):
            # No results
            return {"total": 0, "query": query, "results": []}

        web_env = web_env_el.text.strip()
        query_key = query_key_el.text.strip()

        # Step 2: efetch to get article details
        fetch_params: dict[str, Any] = {
            "db": "pubmed",
            "query_key": query_key,
            "WebEnv": web_env,
            "retmax": rows,
            "retmode": "xml",
            "rettype": "abstract",
        }
        resp = _get("efetch.fcgi", fetch_params)
        fetch_root = ET.fromstring(resp.content)

        results: list[dict[str, Any]] = []
        for article in fetch_root.findall("PubmedArticle"):
            try:
                results.append(_parse_article(article))
            except DataSourceError as exc:
                logger.warning("Failed to parse article: %s", exc)
                continue

        return {"total": total, "query": query, "results": results}

    def get_by_pmid(self, pmid: str) -> dict[str, Any]:
        """Fetch a single article by PMID.

        Args:
            pmid: PubMed ID (numeric string).

        Returns:
            Unified result dict for the article.

        Raises:
            DataSourceError: If PMID is invalid or article not found.
        """
        if not pmid or not pmid.strip().isdigit():
            raise DataSourceError(SOURCE_NAME, f"Invalid PMID: {pmid}")

        cfg = get_config()
        if not cfg.pubmed_email:
            raise DataSourceError(
                SOURCE_NAME,
                "PubMed email not configured. Set PUBMED_EMAIL or "
                "[pubmed].email in config.toml",
            )

        fetch_params: dict[str, Any] = {
            "db": "pubmed",
            "id": pmid.strip(),
            "retmode": "xml",
            "rettype": "abstract",
        }
        resp = _get("efetch.fcgi", fetch_params)
        root = ET.fromstring(resp.content)

        article = root.find("PubmedArticle")
        if article is None:
            raise DataSourceError(SOURCE_NAME, f"PMID {pmid} not found")

        return _parse_article(article)

    def get_by_pmids(self, pmids: Sequence[str]) -> list[dict[str, Any]]:
        """Batch-fetch multiple articles by PMID in a single EFetch request."""
        clean_ids = [
            str(pmid).strip()
            for pmid in pmids
            if str(pmid).strip().isdigit()
        ]
        if not clean_ids:
            return []

        cfg = get_config()
        if not cfg.pubmed_email:
            raise DataSourceError(
                SOURCE_NAME,
                "PubMed email not configured. Set PUBMED_EMAIL or "
                "[pubmed].email in config.toml",
            )

        unique_ids = list(dict.fromkeys(clean_ids))
        resp = _get(
            "efetch.fcgi",
            {
                "db": "pubmed",
                "id": ",".join(unique_ids),
                "retmode": "xml",
                "rettype": "abstract",
            },
        )
        root = ET.fromstring(resp.content)
        by_pmid: dict[str, dict[str, Any]] = {}
        for article in root.findall("PubmedArticle"):
            try:
                parsed = _parse_article(article)
            except DataSourceError as exc:
                logger.warning("Failed to parse batch article: %s", exc)
                continue
            if parsed.get("pmid"):
                by_pmid[str(parsed["pmid"])] = parsed
        return [by_pmid[pid] for pid in unique_ids if pid in by_pmid]

    def get_citation_relations(
        self, identifier: str, relation: str = "both", rows: int = 20
    ) -> dict[str, list[dict[str, Any]]]:
        """Resolve PubMed references and citing articles through ELink + batched EFetch."""
        pmid = str(identifier or "").strip()
        if pmid.upper().startswith("PMID:"):
            pmid = pmid[5:].strip()
        if not pmid.isdigit():
            raise DataSourceError(SOURCE_NAME, f"Invalid PMID: {identifier}")
        result: dict[str, list[dict[str, Any]]] = {"references": [], "cited_by": []}
        links = {
            "references": "pubmed_pubmed_refs",
            "cited_by": "pubmed_pubmed_citedin",
        }
        custom_single_lookup = (
            "get_by_pmid" in self.__dict__
            or type(self).get_by_pmid is not PubMedSource.get_by_pmid
        )
        for edge_relation, linkname in links.items():
            if relation not in {edge_relation, "both"}:
                continue
            response = _get(
                "elink.fcgi",
                {
                    "db": "pubmed",
                    "dbfrom": "pubmed",
                    "id": pmid,
                    "linkname": linkname,
                    "retmode": "json",
                },
            )
            try:
                payload = response.json()
            except ValueError as exc:
                raise DataSourceError(SOURCE_NAME, "Malformed ELink response", exc) from exc
            ids = _extract_elink_ids(payload, linkname)[: max(1, min(rows, 100))]
            if custom_single_lookup:
                records: list[dict[str, Any]] = []
                for linked_id in ids:
                    try:
                        records.append(self.get_by_pmid(linked_id))
                    except DataSourceError:
                        continue
                result[edge_relation] = records
            else:
                try:
                    result[edge_relation] = self.get_by_pmids(ids)
                except DataSourceError:
                    result[edge_relation] = []
        return result

    def lookup_mesh(self, term: str) -> dict[str, Any]:
        """Look up a MeSH descriptor by term.

        Queries the MeSH database via E-utilities to find matching
        descriptor names and unique IDs.

        Args:
            term: Search term to look up in MeSH.

        Returns:
            Dict with keys: term, results (list of {name, mesh_id, ui}).
        """
        if not term or not term.strip():
            raise DataSourceError(SOURCE_NAME, "Empty MeSH lookup term")

        cfg = get_config()
        if not cfg.pubmed_email:
            raise DataSourceError(
                SOURCE_NAME,
                "PubMed email not configured. Set PUBMED_EMAIL or "
                "[pubmed].email in config.toml",
            )

        # Use esearch on MeSH database
        search_params: dict[str, Any] = {
            "db": "mesh",
            "term": term.strip(),
            "retmax": 10,
            "retmode": "xml",
        }
        resp = _get("esearch.fcgi", search_params)
        root = ET.fromstring(resp.content)

        id_list = root.find("IdList")
        if id_list is None or len(id_list) == 0:
            return {"term": term, "results": []}

        ids = [id_el.text.strip() for id_el in id_list.findall("Id") if id_el.text]

        if not ids:
            return {"term": term, "results": []}

        # MeSH EFetch only supports text records. ESummary provides structured
        # descriptor names and UIs for the UIDs returned by ESearch.
        summary_params: dict[str, Any] = {
            "db": "mesh",
            "id": ",".join(ids),
            "retmode": "json",
            "version": "2.0",
        }
        resp = _get("esummary.fcgi", summary_params)
        try:
            payload = resp.json()
        except ValueError as exc:
            raise DataSourceError(
                SOURCE_NAME,
                "Malformed MeSH summary response",
                exc,
            ) from exc

        summary = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(summary, dict):
            raise DataSourceError(SOURCE_NAME, "Malformed MeSH summary response")

        results: list[dict[str, str]] = []
        for uid in ids:
            descriptor = summary.get(uid)
            if not isinstance(descriptor, dict):
                continue
            terms = descriptor.get("ds_meshterms")
            ui = descriptor.get("ds_meshui")
            name = terms[0] if isinstance(terms, list) and terms else ""
            if isinstance(name, str) and name.strip():
                normalized_ui = ui.strip() if isinstance(ui, str) else ""
                results.append(
                    {
                        "name": name.strip(),
                        "mesh_id": normalized_ui,
                        "ui": normalized_ui,
                    }
                )

        return {"term": term, "results": results}
