# tarja_comprehend/_client.py
# Wraps a boto3 Comprehend client. The two PII calls get tarja's Brazilian IDs on top, everything else goes
# straight to the wrapped client. So existing code changes one line:
#     comprehend = ComprehendCompatClient(boto3.client("comprehend"))
# author: https://github.com/macmaia

from __future__ import annotations

from typing import Any


class ComprehendCompatClient:
    """Drop-in for a boto3 Comprehend client. inner=None works offline (tarja only)."""

    def __init__(self, inner: Any = None, *, min_score: float = 0.0, report_invalid: bool = False) -> None:
        self._inner = inner
        self._min_score = min_score
        self._report_invalid = report_invalid

    def detect_pii_entities(self, *, Text: str, LanguageCode: str) -> dict[str, Any]:  # noqa: N803
        from . import detect_pii_entities

        return detect_pii_entities(
            Text=Text,
            LanguageCode=LanguageCode,
            client=self._inner,
            min_score=self._min_score,
            report_invalid=self._report_invalid,
        )

    def contains_pii_entities(self, *, Text: str, LanguageCode: str) -> dict[str, Any]:  # noqa: N803
        from . import contains_pii_entities

        return contains_pii_entities(
            Text=Text,
            LanguageCode=LanguageCode,
            client=self._inner,
            min_score=self._min_score,
            report_invalid=self._report_invalid,
        )

    def __getattr__(self, name: str) -> Any:
        # Only runs for names this class doesn't define. We read _inner via __dict__ on purpose: copy and
        # pickle build the object w/o calling __init__, and self._inner here would call __getattr__ again,
        # forever. Found by the QA review, there's a test for it.
        inner = self.__dict__.get("_inner")
        if inner is None:
            raise AttributeError(f"{name} needs a wrapped Comprehend client")
        return getattr(inner, name)
