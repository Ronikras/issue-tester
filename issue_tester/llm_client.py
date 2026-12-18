"""Communication with the language model through OpenRouter."""

import json
import os
import time
from dataclasses import dataclass

import requests

from issue_tester.config import MODEL

API_URL = "https://openrouter.ai/api/v1/chat/completions"
ANSWER_TIMEOUT_SECONDS = 120
MAX_ATTEMPTS = 6  # the first try and up to 5 more after "too many requests"
WAIT_SECONDS = 15  # the waits grow: 15, 30, 45 ... seconds


class LlmError(Exception):
    """The model did not give a usable answer."""


@dataclass
class LlmAnswer:
    """The answer of the model and what it cost."""

    data: dict
    tokens: int
    cost: float  # in US dollars


@dataclass
class ChatAnswer:
    """One message of the agent and what it cost."""

    message: dict
    tokens: int
    cost: float  # in US dollars


def ask(instructions: str, text: str, schema: dict) -> LlmAnswer:
    """Ask the model one question and get an answer in the form of the schema."""
    request = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": instructions},
            {"role": "user", "content": text},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "answer", "strict": True, "schema": schema},
        },
        # only use providers that can follow the schema
        "provider": {"require_parameters": True},
    }
    response = _send(request)
    try:
        content = response["choices"][0]["message"]["content"]
        return LlmAnswer(
            data=json.loads(content),
            tokens=response["usage"]["total_tokens"],
            cost=response["usage"]["cost"],
        )
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise LlmError("The model answered in an unexpected form.") from error


def chat(messages: list[dict], tools: list[dict]) -> ChatAnswer:
    """Continue a conversation in which the model can use tools."""
    request = {
        "model": MODEL,
        "messages": messages,
        "tools": tools,
        "provider": {"require_parameters": True},
    }
    response = _send(request)
    try:
        return ChatAnswer(
            message=response["choices"][0]["message"],
            tokens=response["usage"]["total_tokens"],
            cost=response["usage"]["cost"],
        )
    except (KeyError, TypeError) as error:
        raise LlmError("The model answered in an unexpected form.") from error


def _send(request: dict) -> dict:
    """Send the request to OpenRouter and return its response.

    When OpenRouter answers "too many requests" (429), wait and try again.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = _post(request)
        if response.status_code != 429 or attempt == MAX_ATTEMPTS:
            break
        wait = _wait_time(response, attempt)
        print(f"  OpenRouter: too many requests, waiting {wait} s ({attempt})")
        time.sleep(wait)
    if not response.ok:
        raise LlmError(f"OpenRouter error {response.status_code}: {response.text}")
    return response.json()


def _post(request: dict) -> requests.Response:
    """Send the request once."""
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise LlmError("OPENROUTER_API_KEY is not set.")
    try:
        return requests.post(
            API_URL,
            headers={"Authorization": f"Bearer {key}"},
            json=request,
            timeout=ANSWER_TIMEOUT_SECONDS,
        )
    except requests.RequestException as error:
        raise LlmError("Cannot connect to OpenRouter.") from error


def _wait_time(response: requests.Response, attempt: int) -> int:
    """How long to wait: as OpenRouter says, or longer after every try."""
    retry_after = response.headers.get("Retry-After", "")
    if retry_after.isdigit():
        return int(retry_after)
    return WAIT_SECONDS * attempt