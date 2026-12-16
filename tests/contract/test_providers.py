"""HTTP-level contract tests with cassettes (no real API calls)."""

import json

import httpx2
import pytest

from conftest import Cassette, anthropic_from, gemini_from, ollama_from
from linguabit.llm.gemini_client import GeminiConfigError
from linguabit.llm.ollama_client import OllamaClient
from linguabit.llm.pricing import GEMINI_FLASH_LITE, HAIKU, cost_usd
from linguabit.llm.types import (
    ChatMessage,
    LLMRefusalError,
    LLMRequest,
    LLMUnavailableError,
    NoCreditError,
)

REQ = LLMRequest(
    task="correction",
    system_prefix="persona",
    system="prompt",
    messages=[ChatMessage(role="user", content="Ontem eu fui no mercado")],
    output_schema={"type": "object", "properties": {}, "additionalProperties": False},
)


def test_estimate_then_complete_against_haiku() -> None:
    cassette = Cassette.load("anthropic_correction")
    client = anthropic_from(cassette)

    estimate = client.estimate(REQ)
    response = client.complete(REQ)

    assert estimate.model == HAIKU and estimate.input_tokens == 812
    assert estimate.usd_max > 0
    assert response.input_tokens == 812 and response.output_tokens == 240
    assert json.loads(response.text)["explanation_language"] == "es"
    assert cassette.exhausted

    sent = cassette.requests[1]["body"]
    assert sent["model"] == HAIKU
    assert sent["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert sent["output_config"]["effort"] == "low"
    assert sent["output_config"]["format"]["type"] == "json_schema"


def test_payment_required_becomes_no_credit() -> None:
    client = anthropic_from(Cassette.load("anthropic_no_credit"))
    with pytest.raises(NoCreditError):
        client.estimate(REQ)


def test_overloaded_is_retryable() -> None:
    cassette = Cassette.load("anthropic_overloaded_then_secondary")
    client = anthropic_from(cassette)
    client.estimate(REQ)
    with pytest.raises(LLMUnavailableError):
        client.complete(REQ)


def test_refusal_is_raised() -> None:
    client = anthropic_from(Cassette.load("anthropic_refusal"))
    with pytest.raises(LLMRefusalError):
        client.complete(REQ)


def test_gemini_generate_content_contract() -> None:
    cassette = Cassette.load("gemini_welcome")
    client = gemini_from(cassette)

    estimate = client.estimate(REQ)
    response = client.complete(REQ)

    assert estimate.provider == "gemini" and estimate.input_tokens == 900
    assert estimate.usd_max == pytest.approx(cost_usd(GEMINI_FLASH_LITE, 900, 4096))
    assert response.output_tokens == 100  # answer + thinking tokens, both billed
    assert json.loads(response.text)["next_step"] == "conversa"
    assert cassette.exhausted

    sent = cassette.requests[1]["body"]
    assert sent["systemInstruction"]["parts"][0]["text"].startswith("persona")
    assert sent["contents"][0]["role"] == "user"
    config = sent["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"] == REQ.output_schema
    assert config["thinkingConfig"] == {"thinkingLevel": "LOW"}


def test_gemini_errors_map_to_policy() -> None:
    client = gemini_from(Cassette.load("gemini_errors"))
    with pytest.raises(LLMUnavailableError):  # 429 quota: retry, then next option
        client.complete(REQ)
    with pytest.raises(LLMRefusalError):  # blocked prompt
        client.complete(REQ)
    with pytest.raises(GeminiConfigError):  # invalid key: not retryable
        client.complete(REQ)


def test_gemini_key_is_sent_in_header_not_url() -> None:
    cassette = Cassette.load("gemini_welcome")
    client = gemini_from(cassette)
    client.estimate(REQ)
    assert "key=" not in cassette.requests[0]["url"]  # never in URLs that end up in logs


def test_ollama_chat_contract() -> None:
    cassette = Cassette.load("ollama_welcome")
    client = ollama_from(cassette)
    assert client.estimate(REQ).usd_max == 0.0
    response = client.complete(REQ)
    assert response.provider == "ollama" and response.usd == 0.0
    sent = cassette.requests[0]["body"]
    assert sent["stream"] is False
    assert sent["messages"][0]["role"] == "system"
    assert sent["format"] == REQ.output_schema
    assert "think" not in sent  # model default unless configured


def test_ollama_think_false_is_sent() -> None:
    cassette = Cassette.load("ollama_welcome")
    http = httpx2.Client(
        base_url="http://ollama.test", transport=httpx2.MockTransport(cassette.handler)
    )
    OllamaClient(http=http, think=False).complete(REQ)
    assert cassette.requests[0]["body"]["think"] is False
