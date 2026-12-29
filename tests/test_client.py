# tests/test_client.py
# The wrapper should be a true drop-in.
import pytest
from fakes import FakeComprehend

from tarja_comprehend import ComprehendCompatClient

CPF = "123.456.789-09"


def test_pii_calls_gain_brazilian_ids():
    fake = FakeComprehend(entities=[{"Score": 0.9, "Type": "NAME", "BeginOffset": 0, "EndOffset": 4}])
    c = ComprehendCompatClient(fake)
    out = c.detect_pii_entities(Text=f"Mary {CPF}", LanguageCode="en")
    assert [e["Type"] for e in out["Entities"]] == ["NAME", "BR_CPF"]


def test_other_calls_pass_through():
    fake = FakeComprehend()
    assert ComprehendCompatClient(fake).detect_sentiment(Text="oi", LanguageCode="pt") == {"Sentiment": "NEUTRAL"}
    assert fake.calls == [("detect_sentiment", {"Text": "oi", "LanguageCode": "pt"})]


def test_offline_mode():
    c = ComprehendCompatClient()
    assert c.contains_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt")["Labels"][0]["Name"] == "BR_CPF"
    with pytest.raises(AttributeError):
        c.detect_sentiment(Text="oi", LanguageCode="pt")


def test_portuguese_through_wrapper_does_not_call_comprehend():
    fake = FakeComprehend()
    ComprehendCompatClient(fake).detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt")
    assert fake.calls == []


def test_settings_carry_through():
    c = ComprehendCompatClient(report_invalid=True)
    out = c.detect_pii_entities(Text="CPF 123.456.789-08", LanguageCode="pt")["Entities"]
    assert out and out[0]["Score"] == 0.0


def test_copy_and_pickle_do_not_recurse():
    # review R2: copy/pickle skip __init__, and __getattr__ used to loop forever
    import copy
    import pickle

    c = ComprehendCompatClient()
    assert copy.copy(c).detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt")["Entities"]
    assert pickle.loads(pickle.dumps(c)).detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt")["Entities"]
