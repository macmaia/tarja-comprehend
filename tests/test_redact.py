# tests/test_redact.py
# Redaction: suspects incl., nothing left behind.
import pytest
import tarja
from fakes import FakeComprehend

from tarja_comprehend import apply_redaction, redact, union_spans

CPF = "123.456.789-09"
CPF_TYPO = "123.456.789-08"
CNPJ = "11.222.333/0001-81"
TEXT = f"Cliente CPF {CPF}, empresa {CNPJ}, outro CPF {CPF_TYPO}. Fim."


def test_replace_mode():
    out = redact(TEXT)
    assert out == "Cliente CPF [BR_CPF], empresa [BR_CNPJ], outro CPF [BR_CPF]. Fim."


def test_mask_mode_keeps_length():
    out = redact(TEXT, mask_mode="MASK", mask_character="#")
    assert len(out) == len(TEXT) and "#" * len(CPF) in out


def test_matches_tarja_mask_span_for_span():
    # tarja.mask writes <TYPE>, we write [TYPE]. Same spans, different brackets.
    assert redact(TEXT) == tarja.mask(TEXT).replace("<", "[").replace(">", "]")


def test_nothing_left_behind():
    out = redact(TEXT)
    assert tarja.find(out, report_invalid=True) == []
    for v in (CPF, CPF_TYPO, CNPJ):
        assert v not in out


def test_suspect_ignores_min_score():
    assert CPF_TYPO not in redact(f"CPF {CPF_TYPO}", min_score=0.99)


def test_comprehend_findings_redacted_in_english():
    text = f"Mary's CPF is {CPF}"
    fake = FakeComprehend(entities=[{"Score": 0.98, "Type": "NAME", "BeginOffset": 0, "EndOffset": 4}])
    assert redact(text, "en", client=fake) == "[NAME]'s CPF is [BR_CPF]"


def test_comprehend_low_score_kept_but_tarja_not():
    text = f"Mary's CPF is {CPF}"
    fake = FakeComprehend(entities=[{"Score": 0.3, "Type": "NAME", "BeginOffset": 0, "EndOffset": 4}])
    assert redact(text, "en", client=fake, min_score=0.5) == "Mary's CPF is [BR_CPF]"


def test_bad_arguments():
    with pytest.raises(ValueError):
        redact(TEXT, mask_mode="HASH")
    with pytest.raises(ValueError):
        redact(TEXT, mask_mode="MASK", mask_character="**")


def test_apply_refuses_overlap_and_out_of_range():
    e1 = {"Type": "A", "BeginOffset": 0, "EndOffset": 5}
    e2 = {"Type": "B", "BeginOffset": 3, "EndOffset": 8}
    with pytest.raises(ValueError):
        apply_redaction("0123456789", [e1, e2])
    with pytest.raises(ValueError):
        apply_redaction("0123", [{"Type": "A", "BeginOffset": 2, "EndOffset": 9}])


def test_no_pii_unchanged():
    assert redact("nada aqui, só texto 2026.") == "nada aqui, só texto 2026."


def test_address_around_cep_fully_redacted():
    # review R1 again, now on the redaction side
    text = "Rua das Flores 10, CEP 22010-000, Rio"
    end = len(text) - 5
    fake = FakeComprehend(entities=[{"Score": 0.9, "Type": "ADDRESS", "BeginOffset": 0, "EndOffset": end}])
    assert redact(text, "en", client=fake) == "[ADDRESS], Rio"


def test_partial_overlap_is_unioned():
    # neither span holds the other. The union covers both, so no leftover chars leak.
    text = f"x Mary {CPF} y"
    b = text.index(CPF)
    fake = FakeComprehend(entities=[{"Score": 0.9, "Type": "NAME", "BeginOffset": 2, "EndOffset": b + 3}])
    out = redact(text, "en", client=fake)
    assert out == "x [BR_CPF] y"
    assert "Mary" not in out and CPF[3:] not in out


def test_union_spans_keeps_longest_type():
    spans = [
        {"Type": "A", "BeginOffset": 0, "EndOffset": 3},
        {"Type": "B", "BeginOffset": 2, "EndOffset": 10},
        {"Type": "C", "BeginOffset": 12, "EndOffset": 14},
    ]
    assert union_spans(spans) == [
        {"Type": "B", "BeginOffset": 0, "EndOffset": 10},
        {"Type": "C", "BeginOffset": 12, "EndOffset": 14},
    ]


@pytest.mark.parametrize("seed", range(50))
def test_random_overlaps_never_leave_a_cpf_behind(seed):
    # property test: whatever junk spans Comprehend sends, redact() leaves no CPF digit in the text.
    # MASK mode keeps the length, so we can check position by position.
    import random

    rnd = random.Random(seed)
    text = f"a {CPF} b {CPF} c " + "z" * 30
    theirs = []
    for _ in range(rnd.randrange(0, 8)):
        b = rnd.randrange(0, len(text) - 1)
        e = rnd.randrange(b + 1, len(text) + 1)
        theirs.append(
            {"Score": rnd.random(), "Type": rnd.choice(["NAME", "SSN", "PHONE"]), "BeginOffset": b, "EndOffset": e}
        )
    out = redact(text, "es", client=FakeComprehend(entities=theirs), mask_mode="MASK", mask_character="#")
    assert len(out) == len(text)
    for i in range(len(text)):
        if text.startswith(CPF, i):
            assert out[i : i + len(CPF)] == "#" * len(CPF)
