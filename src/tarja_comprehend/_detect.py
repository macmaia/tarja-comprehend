# tarja_comprehend/_detect.py
# Turns tarja matches into Comprehend's PII response and merges them w/ Comprehend's own findings.
# Heads-up: the response only ever has type, score and char offsets. Never the value itself, same as
# Comprehend's DetectPiiEntities. Pls keep it that way.
# author: https://github.com/macmaia

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

import tarja

# The only langs Comprehend's PII detection takes (see "Languages supported" in the Comprehend docs).
# Anything else, Portuguese incl., gets UnsupportedLanguageException back, so we just don't send it.
COMPREHEND_PII_LANGUAGES = ("en", "es")


def _check_args(text: Any, language_code: Any) -> None:
    # Error msgs say the type, never the content. A bad call shouldn't leak text into someone's logs.
    if not isinstance(text, str):
        raise TypeError(f"Text must be str, got {type(text).__name__}")
    if not isinstance(language_code, str) or not language_code:
        raise TypeError("LanguageCode must be a non-empty str")


def to_comprehend_entity(match: tarja.Match) -> dict[str, Any]:
    """One tarja Match as one Comprehend entity."""
    # key order follows Comprehend's documented response, just to keep diffs boring
    return {
        "Score": float(match.score),
        "Type": match.entity,
        "BeginOffset": match.start,
        "EndOffset": match.end,
    }


def tarja_entities(
    text: str,
    entities: Iterable[str] | None = None,
    min_score: float = 0.0,
    report_invalid: bool = False,
) -> list[dict[str, Any]]:
    """tarja's findings as Comprehend entities, sorted by offset."""
    found = tarja.find(text, entities=entities, min_score=min_score, report_invalid=report_invalid)
    return sorted((to_comprehend_entity(m) for m in found), key=lambda e: (e["BeginOffset"], e["EndOffset"]))


def labels_from_entities(entities: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """ContainsPiiEntities labels: one per type, w/ the highest score seen."""
    best: dict[str, float] = {}
    for e in entities:
        best[e["Type"]] = max(best.get(e["Type"], 0.0), float(e["Score"]))
    return [{"Name": name, "Score": score} for name, score in sorted(best.items())]


def _overlaps(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return a["BeginOffset"] < b["EndOffset"] and b["BeginOffset"] < a["EndOffset"]


def _length(e: dict[str, Any]) -> int:
    return e["EndOffset"] - e["BeginOffset"]


def _checked_entities(response: Any, text_length: int) -> list[dict[str, Any]]:
    # If we can't read Comprehend's answer, that's an error, not "no PII". Fail closed, always.
    # A missing Score used to turn into 0 and fall under any threshold, i.e. a quiet leak. Not anymore.
    if not isinstance(response, dict) or not isinstance(response.get("Entities"), list):
        raise ValueError("unexpected Comprehend response")
    for e in response["Entities"]:
        ok = (
            isinstance(e, dict)
            and isinstance(e.get("Type"), str)
            and isinstance(e.get("Score"), (int, float))
            and isinstance(e.get("BeginOffset"), int)
            and isinstance(e.get("EndOffset"), int)
            and 0 <= e["BeginOffset"] < e["EndOffset"] <= text_length
        )
        if not ok:
            raise ValueError("unexpected Comprehend entity")
    return response["Entities"]


def merge_entities(ours: list[dict[str, Any]], theirs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Union w/o overlapping spans. On overlap the longer span wins, and on a tie tarja wins.

    Why longer and not "tarja always"? If Comprehend tags a whole ADDRESS and tarja only the CEP inside it,
    keeping the CEP alone would leave the street name out of any redaction. Longer = more covered.
    Heads-up: when two spans only partly overlap, the loser's leftover bit isn't in this list. redact()
    doesn't have that gap, it unions overlapping spans before masking.
    """
    # tarja first so it wins ties (stable sort), then longest first, then higher score
    pool = [(e, 0) for e in ours] + [(e, 1) for e in theirs]
    pool.sort(key=lambda p: (-_length(p[0]), p[1], -float(p[0].get("Score", 0.0))))
    kept: list[dict[str, Any]] = []
    for e, _ in pool:
        if not any(_overlaps(e, k) for k in kept):
            kept.append(e)
    return sorted(kept, key=lambda e: (e["BeginOffset"], e["EndOffset"]))


def comprehend_entities(client: Any, text: str, language_code: str) -> list[dict[str, Any]]:
    """Comprehend's own findings, or [] if it doesn't do PII in that lang. Client errors bubble up as-is."""
    if client is None or language_code not in COMPREHEND_PII_LANGUAGES:
        return []
    return _checked_entities(client.detect_pii_entities(Text=text, LanguageCode=language_code), len(text))


def comprehend_labels(client: Any, text: str, language_code: str) -> list[dict[str, Any]]:
    """Comprehend's ContainsPiiEntities labels, or []."""
    if client is None or language_code not in COMPREHEND_PII_LANGUAGES:
        return []
    response = client.contains_pii_entities(Text=text, LanguageCode=language_code)
    if not isinstance(response, dict) or not isinstance(response.get("Labels"), list):
        raise ValueError("unexpected Comprehend response")
    for label in response["Labels"]:
        if not (
            isinstance(label, dict) and isinstance(label.get("Name"), str) and isinstance(label.get("Score"), (int, float))
        ):
            raise ValueError("unexpected Comprehend label")
    return response["Labels"]


def merge_labels(*groups: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """One label per name, highest score wins."""
    best: dict[str, float] = {}
    for group in groups:
        for label in group:
            best[label["Name"]] = max(best.get(label["Name"], 0.0), float(label["Score"]))
    return [{"Name": n, "Score": s} for n, s in sorted(best.items())]
