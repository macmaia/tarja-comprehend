# examples/lambda_handler.py
# A Lambda that scrubs text before it goes to a model, a log or back as a tool result.
# Event: {"text": "...", "language_code": "pt"}. Returns the redacted text + the PII labels found.
# Set USE_COMPREHEND=1 to also run Amazon Comprehend on en/es text (needs boto3 and the IAM permissions
# comprehend:DetectPiiEntities and comprehend:ContainsPiiEntities).
# Pls don't log event["text"]. It's literally the personal data you're trying to get rid of.
# author: https://github.com/macmaia

import os

from tarja_comprehend import contains_pii_entities, redact

_client = None


def _comprehend():
    # built once per container, and only if you ask for it
    global _client
    if _client is None and os.environ.get("USE_COMPREHEND") == "1":
        import boto3

        _client = boto3.client("comprehend")
    return _client


def handler(event, context=None):
    text = event["text"]
    language = event.get("language_code", "pt")
    client = _comprehend()
    found = contains_pii_entities(Text=text, LanguageCode=language, client=client, report_invalid=True)
    return {
        "redacted": redact(text, language, client=client),
        "labels": [lb["Name"] for lb in found["Labels"]],
    }
