"""The real provider requests for image + document attachments, with mocked transports only.

Bedrock: the Converse request ChatBedrockConverse builds is validated by botocore against the
bedrock-runtime service model (botocore Stubber; dummy credentials, no network). Anthropic: the
Messages payload the SDK would POST. Text-only requests stay plain text on both."""

import copy
import re
from typing import Any

import pytest
from botocore.session import get_session  # type: ignore[import-untyped]
from botocore.stub import Stubber  # type: ignore[import-untyped]
from langchain_anthropic import ChatAnthropic
from langchain_aws import ChatBedrockConverse
from langchain_core.messages import HumanMessage
from pydantic import SecretStr

from ai_code_change_agent.agents.coding.agent import task_message
from ai_code_change_agent.agents.coding.configuration import StoryAttachment
from ai_code_change_agent.application.attachments.collector import model_supports_attachments
from ai_code_change_agent.domain import attachments as rules
from tests.support import attachment_files as files

IMAGES = [
    ("image/png", files.png(4, 4), "png"),
    ("image/jpeg", files.jpeg(4, 4), "jpeg"),
    ("image/gif", files.gif(4, 4, frames=2), "gif"),
    ("image/webp", files.webp(4, 4), "webp"),
]
PDF = files.pdf(2)
# AWS DocumentBlock.name: letters, digits, whitespace, hyphens, parentheses, square brackets; no
# leading/trailing or consecutive whitespace; 1-200 characters.
_BEDROCK_NAME = re.compile(r"(?=.{1,200}$)[A-Za-z0-9\-\(\)\[\]]+( [A-Za-z0-9\-\(\)\[\]]+)*")
MODEL_ID = "us.anthropic.claude-haiku-5-5-20260101-v1:0"
RESPONSE = {
    "output": {"message": {"role": "assistant", "content": [{"text": "OK"}]}},
    "stopReason": "end_turn",
    "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
    "metrics": {"latencyMs": 1},
}


def _att(attachment_id: str, mime: str, content: bytes) -> StoryAttachment:
    return StoryAttachment(
        attachment_id, f"f{attachment_id}", mime, len(content), "0" * 64, content
    )


ALL = (
    *(_att(str(10000 + i), mime, data) for i, (mime, data, _) in enumerate(IMAGES)),
    _att("10010", "application/pdf", PDF),
)


def _bedrock() -> tuple[ChatBedrockConverse, Stubber, list[dict[str, Any]]]:
    client = get_session().create_client(
        "bedrock-runtime",
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )
    sent: list[dict[str, Any]] = []
    # the parameters exactly as langchain-aws passes them to the client (validated below)
    client.meta.events.register(
        "before-parameter-build.bedrock-runtime.Converse",
        lambda params, **_: sent.append(copy.deepcopy(params)),
    )
    stub = Stubber(client)
    model = ChatBedrockConverse(model_id=MODEL_ID, client=client, region_name="us-east-1")
    return model, stub, sent


def test_bedrock_converse_request_with_every_image_format_and_a_pdf_passes_validation() -> None:
    model, stub, sent = _bedrock()
    stub.add_response("converse", copy.deepcopy(RESPONSE))
    with stub:
        reply = model.invoke([task_message("Look at these.", ALL)])
    assert reply.content == "OK"
    (params,) = sent
    _validate(params)  # the exact request passes the service model's validation
    assert params["modelId"] == MODEL_ID
    blocks = params["messages"][0]["content"]
    assert [next(iter(b)) for b in blocks] == ["text", "image", "image", "image", "image",
                                                "document"]  # fmt: skip
    for block, (_, _data, fmt) in zip(blocks[1:5], IMAGES, strict=True):
        assert block["image"]["format"] == fmt
    document = blocks[5]["document"]
    assert document["format"] == "pdf" and document["name"] == "attachment-10010"
    assert _BEDROCK_NAME.fullmatch(document["name"])


def test_bedrock_receives_raw_bytes_not_base64_text() -> None:
    from langchain_aws.chat_models.bedrock_converse import _messages_to_bedrock

    converted, _ = _messages_to_bedrock([task_message("t", ALL)])
    sources = [next(iter(b.values()))["source"]["bytes"] for b in converted[0]["content"][1:]]
    assert all(isinstance(s, bytes) for s in sources)
    assert sources == [a.content for a in ALL]


def test_document_names_follow_the_bedrock_rules_for_any_jira_id() -> None:
    for attachment_id in ("1", "10010", "9" * 40):
        assert _BEDROCK_NAME.fullmatch(rules.document_name(attachment_id))
    # langchain-aws does not sanitise names: a filename would be passed through unchanged
    from langchain_aws.chat_models.bedrock_converse import _messages_to_bedrock

    raw = HumanMessage(
        content=[
            {
                "type": "file",
                "base64": "JVBERi0=",
                "mime_type": "application/pdf",
                "name": "../my  spec.pdf",
            }
        ]
    )
    converted, _ = _messages_to_bedrock([raw])
    assert converted[0]["content"][0]["document"]["name"] == "../my  spec.pdf"
    assert not _BEDROCK_NAME.fullmatch("../my  spec.pdf")  # why the id-based name is used


def test_bedrock_text_only_request_is_unchanged() -> None:
    model, stub, sent = _bedrock()
    stub.add_response("converse", copy.deepcopy(RESPONSE))
    with stub:
        model.invoke([task_message("just text")])
    assert sent[0]["messages"][0]["content"] == [{"text": "just text"}]


def test_the_converse_validator_rejects_an_invalid_document_block() -> None:
    from botocore.exceptions import ParamValidationError  # type: ignore[import-untyped]

    bad_document = {"format": "pdf", "source": {"bytes": PDF}}  # no name: invalid
    with pytest.raises(ParamValidationError, match="name"):
        _validate({"modelId": MODEL_ID,
                   "messages": [{"role": "user", "content": [{"document": bad_document}]}]})  # fmt: skip


def _validate(params: dict[str, Any]) -> None:
    """botocore's own parameter validation against the bedrock-runtime Converse input shape."""
    from botocore.validate import validate_parameters  # type: ignore[import-untyped]

    client = get_session().create_client(
        "bedrock-runtime", region_name="us-east-1", aws_access_key_id="test",
        aws_secret_access_key="test",
    )  # fmt: skip
    validate_parameters(params, client.meta.service_model.operation_model("Converse").input_shape)


def test_anthropic_payload_parity_for_every_image_format_and_a_pdf() -> None:
    model = ChatAnthropic(model="claude-haiku-5-5", api_key=SecretStr("test-key"), max_retries=0)
    payload = model._get_request_payload([task_message("Look at these.", ALL)])
    blocks = payload["messages"][0]["content"]
    assert [b["type"] for b in blocks] == ["text", "image", "image", "image", "image", "document"]
    assert [b["source"]["media_type"] for b in blocks[1:]] == [a.mime_type for a in ALL]
    assert all(b["source"]["type"] == "base64" for b in blocks[1:])
    text_only = model._get_request_payload([task_message("just text")])
    assert text_only["messages"][0]["content"] == "just text"


@pytest.mark.parametrize(
    ("provider", "model", "supported"),
    [
        ("bedrock", "us.anthropic.claude-haiku-5-5-20260101-v1:0", True),
        ("bedrock", "eu.anthropic.claude-sonnet-5-5-v1:0", True),
        ("bedrock", "global.anthropic.claude-opus-5-5-v1:0", True),
        ("bedrock", "anthropic.claude-3-haiku-20240307-v1:0", True),
        ("bedrock", "meta.llama3-70b-instruct-v1:0", False),
        ("anthropic", "claude-haiku-5-5", True),
    ],
)
def test_inference_profile_ids_are_multimodal(provider: str, model: str, supported: bool) -> None:
    assert model_supports_attachments(provider, model) is supported
