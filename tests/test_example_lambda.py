# tests/test_example_lambda.py
# The example we ship actually runs.
import importlib.util
from pathlib import Path

EX = Path(__file__).resolve().parents[1] / "examples" / "lambda_handler.py"


def load():
    spec = importlib.util.spec_from_file_location("lambda_handler", EX)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_handler_redacts_without_boto3(monkeypatch):
    monkeypatch.delenv("USE_COMPREHEND", raising=False)
    out = load().handler({"text": "reembolso no CPF 123.456.789-09 e 123.456.789-08"})
    assert out == {"redacted": "reembolso no CPF [BR_CPF] e [BR_CPF]", "labels": ["BR_CPF"]}
