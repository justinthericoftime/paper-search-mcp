# paper_search/csl_json.py
"""Paper -> CSL-JSON adapter.

Luca-trim addition (not upstream). Converts this package's internal `Paper`
dataclass (paper_search.paper.Paper) into a single CSL-JSON item dict, the
citeproc-json shape consumed by pandoc/citeproc and by Luca's doc-cite-verify
`verify_reference` tool (see docs/builds/26-07-30_doc-suite/DESIGN.md §2, D7).

CSL-JSON reference: https://docs.citationstyles.org/en/stable/specification.html#appendix-iv-variables
This module targets the small variable subset doc-cite-verify actually needs —
it is not a general-purpose CSL-JSON serializer.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .paper import Paper

# CSL-JSON "type" values are drawn from a fixed vocabulary (article-journal,
# paper-conference, webpage, ...). This package only ever produces papers
# pulled from academic-metadata sources, so "article-journal" is the correct
# default for every source it supports (Crossref, arXiv, OpenAlex).
DEFAULT_CSL_TYPE = "article-journal"


def _split_author(name: str) -> Dict[str, str]:
    """Split a free-text author name into CSL-JSON {family, given}.

    Handles the two shapes this package's searchers actually emit:
    "Family, Given" (Crossref-style, comma present) and "Given Family"
    (arXiv/OpenAlex-style, space-separated, comma absent). A single-token
    name (organization author, initials-only) is treated as family-only.
    """
    name = (name or "").strip()
    if not name:
        return {"family": "", "given": ""}
    if "," in name:
        family, _, given = name.partition(",")
        return {"family": family.strip(), "given": given.strip()}
    parts = name.rsplit(" ", 1)
    if len(parts) == 1:
        return {"family": parts[0], "given": ""}
    given, family = parts[0], parts[1]
    return {"family": family.strip(), "given": given.strip()}


def _date_parts(paper: Paper) -> Optional[Dict[str, List[List[int]]]]:
    dt = paper.published_date
    if dt is None:
        return None
    parts = [dt.year]
    # Only descend to month/day if the datetime actually carries them
    # (some sources hand back year-only precision zeroed to Jan 1).
    if not (dt.month == 1 and dt.day == 1):
        parts.append(dt.month)
        parts.append(dt.day)
    return {"date-parts": [parts]}


def to_csl_json(paper: Paper, *, csl_type: str = DEFAULT_CSL_TYPE) -> Dict[str, Any]:
    """Convert a Paper into one CSL-JSON item dict.

    Returns the fixed field set doc-cite-verify.verify_reference compares
    against stated reference-entry text: type, title, author, issued, DOI,
    URL, publisher. Omits keys whose source value is empty/unknown rather
    than emitting them as "" — CSL-JSON consumers treat a present-but-empty
    variable as data, not absence.
    """
    item: Dict[str, Any] = {
        "id": paper.paper_id or paper.doi or paper.url,
        "type": csl_type,
    }
    if paper.title:
        item["title"] = paper.title
    if paper.authors:
        item["author"] = [_split_author(a) for a in paper.authors]
    issued = _date_parts(paper)
    if issued:
        item["issued"] = issued
    if paper.doi:
        item["DOI"] = paper.doi
    if paper.url:
        item["URL"] = paper.url
    publisher = (paper.extra or {}).get("publisher")
    if publisher:
        item["publisher"] = publisher
    return item
