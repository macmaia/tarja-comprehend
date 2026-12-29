# tarja_comprehend/_redact.py
# Removes PII w/ the two modes Comprehend's redaction has: MASK (every char becomes the mask char) and
# REPLACE_WITH_PII_ENTITY_TYPE (the span becomes [TYPE]).
# Suspects, i.e. values w/ a wrong check digit, are ALWAYS removed and never filtered by score. That's the
# same promise tarja.mask() makes, and it's on purpose: a "CPF" w/ a typo is usually still somebody's CPF.
# The output format is ours. We don't claim it's byte-for-byte what Comprehend's batch jobs write.
# author: https://github.com/macmaia

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ._detect import _check_args, comprehend_entities, tarja_entities

MASK_MODES = ("MASK", "REPLACE_WITH_PII_ENTITY_TYPE")


def union_spans(entities: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Glue overlapping spans into one region, so nothing between them is left out.

    The region keeps the type of its longest member (ties: the first one seen). Used by redact(), where
    coverage matters more than a pretty label.
    """
    spans = sorted(entities, key=lambda e: (e["BeginOffset"], -e["EndOffset"]))
    regions: list[dict[str, Any]] = []
    longest: list[int] = []
    for e in spans:
        size = e["EndOffset"] - e["BeginOffset"]
        if regions and e["BeginOffset"] < regions[-1]["EndOffset"]:
            r = regions[-1]
            r["EndOffset"] = max(r["EndOffset"], e["EndOffset"])
            if size > longest[-1]:
                r["Type"], longest[-1] = e["Type"], size
        else:
            regions.append({"Type": e["Type"], "BeginOffset": e["BeginOffset"], "EndOffset": e["EndOffset"]})
            longest.append(size)
    return regions


def apply_redaction(
    text: str,
    entities: Iterable[dict[str, Any]],
    mask_mode: str = "REPLACE_WITH_PII_ENTITY_TYPE",
    mask_character: str = "*",
) -> str:
    """Redact the given Comprehend-shaped entities. Overlaps get refused, not guessed (use union_spans first)."""
    if mask_mode not in MASK_MODES:
        raise ValueError(f"mask_mode must be one of {MASK_MODES}")
    if not isinstance(mask_character, str) or len(mask_character) != 1:
        raise ValueError("mask_character must be exactly one char")
    spans = sorted(entities, key=lambda e: (e["BeginOffset"], e["EndOffset"]))
    for a, b in zip(spans, spans[1:], strict=False):
        if b["BeginOffset"] < a["EndOffset"]:
            # same rule as tarja.mask(): overlapping spans quietly wreck the text, so we stop right here
            raise ValueError("overlapping entities")
    out: list[str] = []
    pos = 0
    for e in spans:
        b, end = e["BeginOffset"], e["EndOffset"]
        if not (0 <= b < end <= len(text)):
            raise ValueError("entity offsets outside the text")
        out.append(text[pos:b])
        out.append(mask_character * (end - b) if mask_mode == "MASK" else f"[{e['Type']}]")
        pos = end
    out.append(text[pos:])
    return "".join(out)


def redact(
    Text: str,  # noqa: N803 (boto3's name, kept on purpose)
    LanguageCode: str = "pt",  # noqa: N803
    *,
    mask_mode: str = "REPLACE_WITH_PII_ENTITY_TYPE",
    mask_character: str = "*",
    entities: Iterable[str] | None = None,
    min_score: float = 0.0,
    client: Any = None,
) -> str:
    """Detect and redact in one go.

    tarja suspects always go. W/ a Comprehend client and LanguageCode en/es, Comprehend's findings at or
    above min_score go too. Overlapping findings are unioned first, so nothing slips through the cracks.
    """
    _check_args(Text, LanguageCode)
    # report_invalid=True here and only here, exactly like tarja.mask()
    ours = tarja_entities(Text, entities, min_score, report_invalid=True)
    theirs = [e for e in comprehend_entities(client, Text, LanguageCode) if float(e["Score"]) >= min_score]
    return apply_redaction(Text, union_spans(ours + theirs), mask_mode, mask_character)
