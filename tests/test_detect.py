# tests/test_detect.py
# tarja-only detection, in Comprehend's shape.
import json

import pytest
import tarja

from tarja_comprehend import contains_pii_entities, detect_pii_entities

CPF = "123.456.789-09"  # valid check digit
CPF_TYPO = "123.456.789-08"  # wrong check digit
CNPJ = "11.222.333/0001-81"  # valid
CNPJ_ALNUM = "12.ABC.345/01DE-35"  # alphanumeric example from Receita Federal


def test_response_shape_matches_comprehend():
    out = detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt")
    assert set(out) == {"Entities"}
    (e,) = out["Entities"]
    assert set(e) == {"Score", "Type", "BeginOffset", "EndOffset"}
    assert e["Type"] == "BR_CPF" and isinstance(e["Score"], float)


def test_offsets_point_at_the_value():
    text = f"Olá, ação: CPF {CPF} 🙂 e CNPJ {CNPJ}."
    out = detect_pii_entities(Text=text, LanguageCode="pt")["Entities"]
    spans = {text[e["BeginOffset"] : e["EndOffset"]] for e in out}
    assert spans == {CPF, CNPJ}


def test_same_offsets_as_tarja_find():
    text = f"CPF {CPF}, CNPJ {CNPJ} e de novo {CPF}"
    found = detect_pii_entities(Text=text, LanguageCode="pt")["Entities"]
    ours = [(e["Type"], e["BeginOffset"], e["EndOffset"]) for e in found]
    ref = sorted((m.entity, m.start, m.end) for m in tarja.find(text))
    assert sorted(ours) == ref


def test_no_keyword_still_found():
    # Macie and CloudWatch want "cpf" near the number. tarja just checks the check digit.
    out = detect_pii_entities(Text=f"manda pro {CPF}", LanguageCode="pt")["Entities"]
    assert [e["Type"] for e in out] == ["BR_CPF"]


def test_alphanumeric_cnpj():
    if not tarja.validate("BR_CNPJ", CNPJ_ALNUM):
        pytest.skip("example not valid under this tarja version")
    out = detect_pii_entities(Text=f"CNPJ {CNPJ_ALNUM}", LanguageCode="pt")["Entities"]
    assert [e["Type"] for e in out] == ["BR_CNPJ"]


def test_suspect_only_when_asked():
    text = f"CPF {CPF_TYPO}"
    assert detect_pii_entities(Text=text, LanguageCode="pt")["Entities"] == []
    out = detect_pii_entities(Text=text, LanguageCode="pt", report_invalid=True)["Entities"]
    assert [(e["Type"], e["Score"]) for e in out] == [("BR_CPF", 0.0)]


def test_value_never_in_response():
    text = f"CPF {CPF} CNPJ {CNPJ}"
    blob = json.dumps(detect_pii_entities(Text=text, LanguageCode="pt", report_invalid=True))
    blob += json.dumps(contains_pii_entities(Text=text, LanguageCode="pt"))
    for v in (CPF, CNPJ, "12345678909", "11222333000181"):
        assert v not in blob


def test_errors_do_not_echo_text():
    with pytest.raises(TypeError) as exc:
        detect_pii_entities(Text=b"CPF 12345678909", LanguageCode="pt")
    assert "12345678909" not in str(exc.value)
    with pytest.raises(TypeError):
        detect_pii_entities(Text="x", LanguageCode="")


def test_keyword_only_like_boto3():
    with pytest.raises(TypeError):
        detect_pii_entities(f"CPF {CPF}", "pt")  # positional args get refused, like boto3


def test_contains_labels():
    out = contains_pii_entities(Text=f"CPF {CPF} e {CPF}, CNPJ {CNPJ}", LanguageCode="pt")
    assert [lb["Name"] for lb in out["Labels"]] == ["BR_CNPJ", "BR_CPF"]
    assert set(out["Labels"][0]) == {"Name", "Score"}


def test_empty_text():
    assert detect_pii_entities(Text="", LanguageCode="pt") == {"Entities": []}
    assert contains_pii_entities(Text="", LanguageCode="pt") == {"Labels": []}
