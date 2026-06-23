# Lightweight LLM Client — urllib-based, No SDK Dependency

## Purpose

A minimal LLM client using `urllib.request` for any OpenAI-compatible `/v1/chat/completions` endpoint. No OpenAI Python SDK required. Designed for pipeline stages that need LLM calls but should be lightweight, easily mockable in tests, and gracefully degradable.

## Architecture

```
LLMClient
├── __init__(base_url, model, api_key, max_tokens, temperature, timeout, max_retries, retry_delay)
├── client (property) → lazy-init OpenAI client for SDK-based fallback
├── chat(messages, system, response_format) → LLMResponse
├── chat_text(prompt, system) → str
├── chat_json(prompt, system) → dict
└── from_config(config) → LLMClient (factory)
```

## Configuration Sources (priority order)

1. **Config dict** — `config["llm"]` from pipeline-config.yaml
2. **Environment variables** — `LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_MAX_TOKENS`, `LLM_TEMPERATURE`, `LLM_TIMEOUT`
3. **YAML file path** — `from_config("/path/to/config.yaml")`
4. **Defaults** — `base_url: http://localhost:8080/v1`, `model: gpt-4`, `max_tokens: 4096`

## YAML Config Section

```yaml
llm:
  base_url: "http://pop-os:8080/v1"
  api_key: ""              # Optional — empty for local models
  model: "qwen3.6:27b"
  max_tokens: 8192
  temperature: 0.7
  timeout: 180             # seconds
  max_retries: 3
  retry_delay: 2.0         # exponential backoff base
```

## LLMResponse Dataclass

```python
@dataclass
class LLMResponse:
    content: str | dict
    model: str = ""
    usage: dict = None
    error: str | None = None

    @property
    def is_error(self):
        return self.error is not None
```

## Implementation Notes

- Uses `urllib.request.Request` + `urllib.request.urlopen` — no external SDK dependency
- `with urlopen() as resp:` context manager — mock must support `__enter__`/`__exit__`
- Retry with exponential backoff: `retry_delay * (2 ** attempt)`
- HTTP errors (429, 500) and connection errors all retry
- Final failure returns `LLMResponse(content="", error="...")` — never raises
- `chat_text()` returns `""` on error; `chat_json()` returns `{}` on error
- `chat_json()` parses LLM response content as JSON, handles `response_format={"type": "json_object"}`

## Test Mocking

```python
from unittest.mock import MagicMock, patch
import json

def _mock_response(body_dict):
    mock = MagicMock()
    mock.read.return_value = json.dumps(body_dict).encode()
    mock.getcode.return_value = 200
    mock.__enter__ = MagicMock(return_value=mock)  # CRITICAL for `with`
    mock.__exit__ = MagicMock(return_value=False)
    return mock

with patch("urllib.request.urlopen", return_value=_mock_response({
    "choices": [{"message": {"content": "Hello"}}]
})):
    result = client.chat_text("prompt")
    assert result == "Hello"
```

## Wiring Into Agent Orchestrator

```python
class AgentOrchestrator:
    def __init__(self, llm_client=None):
        self.llm_client = llm_client

    def _generate_spec(self, input_text, ...):
        if self.llm_client:
            result = self.llm_client.chat_text(
                self._build_spec_prompt(input_text),
                system=SPEC_SYSTEM_PROMPT
            )
        else:
            result = f"Generated spec for: {input_text}"  # stub
        return self._parse_spec(result)
```

## When to Use vs. OpenAI SDK

- **urllib client**: Lightweight pipelines, test-heavy codebases, no SDK dependency needed
- **OpenAI SDK**: Production apps needing streaming, function calling, built-in retry

## Pitfalls

- **`with urlopen() as resp:` requires context manager mock** — Without `mock.__enter__`/`mock.__exit__`, the mock returns a new MagicMock on each `__enter__` call, causing `read()` to return a new MagicMock instead of the bytes.
- **JSON content vs. string content** — LLMs returning JSON in `content` field need `json.loads(content)` to parse. `chat_json()` does this; `chat_text()` returns raw.
- **`response_format: {"type": "json_object"}`** — This tells the LLM to output valid JSON. Not all local models support this — verify with your model.
- **Empty `api_key`** — Local models (vLLM, llama.cpp) often work without API keys. The client handles empty keys by sending `Authorization: Bearer *** (empty token).
- **Timeout on local models** — For 27B+ local models, set `timeout >= 300` for medium outputs and `>= 900` for large outputs.