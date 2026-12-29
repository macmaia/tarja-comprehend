# tarja_comprehend/__init__.py
# Speaks Amazon Comprehend's PII dialect (same call names, same response JSON) and answers w/ tarja's
# Brazilian IDs, checked by check digit. Comprehend only does PII in English and Spanish and has no plugin
# hook, so this is a compatible layer, not a fork.
# author: https://github.com/macmaia

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ._client import ComprehendCompatClient
from ._detect import (
    COMPREHEND_PII_LANGUAGES,
    _check_args,
    comprehend_entities,
    comprehend_labels,
    labels_from_entities,
    merge_entities,
    merge_labels,
    tarja_entities,
    to_comprehend_entity,
)
from ._redact import MASK_MODES, apply_redaction, redact, union_spans

__all__ = [
    "COMPREHEND_PII_LANGUAGES",
    "MASK_MODES",
    "ComprehendCompatClient",
    "apply_redaction",
    "contains_pii_entities",
    "detect_pii_entities",
    "merge_entities",
    "redact",
    "to_comprehend_entity",
    "union_spans",
]
__version__ = "0.1.0"


def detect_pii_entities(
    *,
    Text: str,  # noqa: N803 (boto3's name, kept on purpose)
    LanguageCode: str,  # noqa: N803
    entities: Iterable[str] | None = None,
    min_score: float = 0.0,
    report_invalid: bool = False,
    client: Any = None,
) -> dict[str, Any]:
    """Same call and response shape as boto3's comprehend.detect_pii_entities, for Brazilian IDs.

    Keyword-only and capitalised like boto3, so existing calls keep working as they are.
    W/ a boto3 Comprehend client and LanguageCode en/es, Comprehend's own findings get merged in. For any
    other lang Comprehend isn't called at all (it'd refuse anyway).

    report_invalid=True also returns look-alikes w/ a WRONG check digit, at Score 0. Those are usually real
    IDs w/ a typo, and a score threshold throws them away. So to remove PII use redact(), not a threshold.
    """
    _check_args(Text, LanguageCode)
    ours = tarja_entities(Text, entities, min_score, report_invalid)
    return {"Entities": merge_entities(ours, comprehend_entities(client, Text, LanguageCode))}


def contains_pii_entities(
    *,
    Text: str,  # noqa: N803
    LanguageCode: str,  # noqa: N803
    entities: Iterable[str] | None = None,
    min_score: float = 0.0,
    report_invalid: bool = False,
    client: Any = None,
) -> dict[str, Any]:
    """Same shape as comprehend.contains_pii_entities: {"Labels": [{"Name", "Score"}]}."""
    _check_args(Text, LanguageCode)
    ours = labels_from_entities(tarja_entities(Text, entities, min_score, report_invalid))
    return {"Labels": merge_labels(ours, comprehend_labels(client, Text, LanguageCode))}
