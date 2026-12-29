# tests/test_stubber.py
# Same calls as the fake-client tests, but thru botocore's Stubber. It checks each request + canned response
# against the Comprehend API model botocore ships w/. Wrong param name, wrong type, or a reply shape the real
# API wouldn't send -> test fails.
# Offline, no AWS acct needed. Not the live API, just its contract (still way better than the fake alone).
import pytest

boto3 = pytest.importorskip("boto3")  # dev-only, the package itself never imports boto3
from botocore.exceptions import ClientError  # noqa: E402
from botocore.stub import Stubber  # noqa: E402

from tarja_comprehend import ComprehendCompatClient, contains_pii_entities, detect_pii_entities, redact  # noqa: E402

CPF = "123.456.789-09"


@pytest.fixture
def stubbed():
    # dummy creds + fixed region so it never reads ~/.aws on whoever's machine
    client = boto3.client(
        "comprehend", region_name="us-east-1", aws_access_key_id="testing", aws_secret_access_key="testing"
    )
    with Stubber(client) as stub:
        yield client, stub
        stub.assert_no_pending_responses()


def test_detect_request_and_response_match_the_api_model(stubbed):
    client, stub = stubbed
    text = f"Mary's CPF is {CPF}"
    stub.add_response(
        "detect_pii_entities",
        {"Entities": [{"Score": 0.99, "Type": "NAME", "BeginOffset": 0, "EndOffset": 4}]},
        expected_params={"Text": text, "LanguageCode": "en"},
    )
    out = detect_pii_entities(Text=text, LanguageCode="en", client=client)["Entities"]
    assert [e["Type"] for e in out] == ["NAME", "BR_CPF"]


def test_contains_request_and_response_match_the_api_model(stubbed):
    client, stub = stubbed
    text = f"Mary {CPF}"
    stub.add_response(
        "contains_pii_entities",
        {"Labels": [{"Name": "NAME", "Score": 0.98}]},
        expected_params={"Text": text, "LanguageCode": "en"},
    )
    names = [lbl["Name"] for lbl in contains_pii_entities(Text=text, LanguageCode="en", client=client)["Labels"]]
    assert names == ["BR_CPF", "NAME"]


def test_wrapper_over_a_real_boto3_client(stubbed):
    client, stub = stubbed
    stub.add_response("detect_pii_entities", {"Entities": []}, expected_params={"Text": f"CPF {CPF}", "LanguageCode": "es"})
    out = ComprehendCompatClient(client).detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="es")
    assert [e["Type"] for e in out["Entities"]] == ["BR_CPF"]


def test_portuguese_never_reaches_the_client(stubbed):
    # no response queued: any call would blow up inside the Stubber
    client, _ = stubbed
    out = detect_pii_entities(Text=f"CPF {CPF}", LanguageCode="pt", client=client)["Entities"]
    assert [e["Type"] for e in out] == ["BR_CPF"]


@pytest.mark.parametrize("code", ["TooManyRequestsException", "TextSizeLimitExceededException", "InternalServerException"])
def test_api_errors_are_raised_not_read_as_no_pii(stubbed, code):
    client, stub = stubbed
    stub.add_client_error("detect_pii_entities", service_error_code=code, http_status_code=400)
    with pytest.raises(ClientError) as err:
        redact(f"Mary {CPF}", "en", client=client)
    assert err.value.response["Error"]["Code"] == code


def test_the_fake_clients_canned_shapes_are_valid_api_responses(stubbed):
    # the hand-written replies in the other tests only count if the real API could send them.
    # add_response checks the shape vs the model and blows up if it's off
    client, stub = stubbed
    stub.add_response(
        "detect_pii_entities", {"Entities": [{"Score": 0.9, "Type": "ADDRESS", "BeginOffset": 0, "EndOffset": 10}]}
    )
    stub.add_response("contains_pii_entities", {"Labels": [{"Name": "NAME", "Score": 0.9}]})
    client.detect_pii_entities(Text="x" * 10, LanguageCode="en")
    client.contains_pii_entities(Text="x", LanguageCode="en")
