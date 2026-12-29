# tests/fakes.py
# Stands in for a boto3 Comprehend client. Records the calls, never touches the network.


class FakeComprehend:
    def __init__(self, entities=None, labels=None, error=None):
        self.entities = entities or []
        self.labels = labels or []
        self.error = error
        self.calls = []

    def detect_pii_entities(self, **kwargs):
        self.calls.append(("detect_pii_entities", kwargs))
        if self.error:
            raise self.error
        return {"Entities": list(self.entities)}

    def contains_pii_entities(self, **kwargs):
        self.calls.append(("contains_pii_entities", kwargs))
        if self.error:
            raise self.error
        return {"Labels": list(self.labels)}

    def detect_sentiment(self, **kwargs):
        self.calls.append(("detect_sentiment", kwargs))
        return {"Sentiment": "NEUTRAL"}
