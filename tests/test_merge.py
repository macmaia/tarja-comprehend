# tests/test_merge.py
# Merging w/ Comprehend's own findings.
import pytest
from fakes import FakeComprehend

from tarja_comprehend import contains_pii_entities, detect_pii_entities

CPF = "123.456.789-09"


def ent(t, b, e, s=0.99):
    return {"Score": s, "Type": t, "BeginOffset": b, "EndOffset": e}


def test_portuguese_never_calls_comprehend():
    fake = FakeComprehend()
    detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt", client=fake)
    contains_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt", client=fake)
    assert fake.calls == []


def test_english_adds_comprehend_findings():
    text = f"Mary's CPF is {CPF}"
    fake = FakeComprehend(entities=[ent("NAME", 0, 4)])
    out = detect_pii_entities(Text=text, LanguageCode="en", client=fake)["Entities"]
    assert [e["Type"] for e in out] == ["NAME", "BR_CPF"]
    assert fake.calls == [("detect_pii_entities", {"Text": text, "LanguageCode": "en"})]


def test_tarja_wins_on_overlap():
    text = f"Mary's CPF is {CPF}"
    start = text.index(CPF)
    fake = FakeComprehend(entities=[ent("SSN", start, start + 11, 0.999)])
    out = detect_pii_entities(Text=text, LanguageCode="en", client=fake)["Entities"]
    assert [e["Type"] for e in out] == ["BR_CPF"]


@pytest.mark.parametrize("seed", range(20))
def test_output_never_overlaps(seed):
    import random

    rnd = random.Random(seed)
    text = f"x {CPF} y " * 3 + "z" * 40
    theirs = []
    for _ in range(8):
        b = rnd.randrange(0, len(text) - 1)
        theirs.append(ent(rnd.choice(["NAME", "PHONE", "SSN"]), b, rnd.randrange(b + 1, len(text) + 1), rnd.random()))
    out = detect_pii_entities(Text=text, LanguageCode="es", client=FakeComprehend(entities=theirs))["Entities"]
    for a, b in zip(out, out[1:], strict=False):
        assert a["EndOffset"] <= b["BeginOffset"]
    # every CPF has to sit inside some kept span. Under "longer wins" it may carry Comprehend's label.
    starts = [i for i in range(len(text)) if text.startswith(CPF, i)]
    for s in starts:
        assert any(e["BeginOffset"] <= s and s + len(CPF) <= e["EndOffset"] for e in out) or any(
            e["BeginOffset"] < s + len(CPF) and s < e["EndOffset"] for e in out
        )


def test_comprehend_failure_propagates():
    class ThrottledError(Exception):
        pass

    with pytest.raises(ThrottledError):
        detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="en", client=FakeComprehend(error=ThrottledError()))


def test_unreadable_response_is_an_error():
    class Broken:
        def detect_pii_entities(self, **kw):
            return {"Oops": []}

    with pytest.raises(ValueError):
        detect_pii_entities(Text="hello", LanguageCode="en", client=Broken())


def test_labels_merge_highest_score():
    fake = FakeComprehend(labels=[{"Name": "NAME", "Score": 0.9}, {"Name": "BR_CPF", "Score": 0.2}])
    out = contains_pii_entities(Text=f"CPF {CPF}", LanguageCode="en", client=fake)["Labels"]
    names = {lb["Name"]: lb["Score"] for lb in out}
    assert set(names) == {"NAME", "BR_CPF"} and names["BR_CPF"] > 0.2


def test_longer_comprehend_span_wins_over_inner_tarja_match():
    # review R1: an ADDRESS holding a CEP must stay whole, or the street name leaks
    text = "Rua das Flores 10, CEP 22010-000, Rio"
    fake = FakeComprehend(entities=[ent("ADDRESS", 0, len(text) - 5)])
    out = detect_pii_entities(Text=text, LanguageCode="en", client=fake)["Entities"]
    assert [e["Type"] for e in out] == ["ADDRESS"]


def test_tie_goes_to_tarja():
    text = f"id {CPF}"
    b = text.index(CPF)
    fake = FakeComprehend(entities=[ent("SSN", b, b + len(CPF), 0.999)])
    assert [e["Type"] for e in detect_pii_entities(Text=text, LanguageCode="en", client=fake)["Entities"]] == ["BR_CPF"]


@pytest.mark.parametrize(
    "bad",
    [
        {"Type": "NAME", "BeginOffset": 0, "EndOffset": 4},  # no Score
        {"Score": 0.9, "Type": "NAME", "BeginOffset": 0, "EndOffset": 999},  # past the end
        {"Score": 0.9, "Type": "NAME", "BeginOffset": 3, "EndOffset": 3},  # empty span
        {"Score": "high", "Type": "NAME", "BeginOffset": 0, "EndOffset": 4},  # not a number
    ],
)
def test_bad_comprehend_entities_fail_closed(bad):
    # review R3: a broken entity is an error, never a quiet "nothing found"
    with pytest.raises(ValueError):
        detect_pii_entities(Text="Mary here", LanguageCode="en", client=FakeComprehend(entities=[bad]))


def test_bad_comprehend_label_fails_closed():
    with pytest.raises(ValueError):
        contains_pii_entities(Text="Mary", LanguageCode="en", client=FakeComprehend(labels=[{"Name": "NAME"}]))
