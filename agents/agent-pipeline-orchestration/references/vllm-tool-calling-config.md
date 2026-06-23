# vLLM Tool-Calling Configuration for Local LLM Pipelines

## Known-Working vLLM Startup (Qwen3.6-27B-AWQ-INT4)

Discovered running on 2026-06-01:

```bash
vllm serve /model \
  --served-model-name Qwen3.6-27B-AWQ-INT4 \
  --max-model-len 128000 \
  --gpu-memory-utilization 0.95 \
  --kv-cache-dtype fp8_e4m3 \
  --max-num-seqs 6 \
  --max-num-batched-tokens 4096 \
  --enable-chunked-prefill \
  --enable-auto-tool-choice \
  --tool-call-parser qwen3_coder \
  --trust-remote-code
```

**Critical flags for tool calling:**
- `--enable-auto-tool-choice` — enables the model to decide when to call tools
- `--tool-call-parser qwen3_coder` — parses tool-call output in Qwen3 Coder format

Without these flags, the model will NOT emit structured tool calls even if the model architecture supports them.

## Hermes Custom Provider Routing Gap

**Problem:** vLLM has tool calling enabled, but Hermes agent sessions using `provider: custom` with `custom_providers: []` (empty) cannot route function calls. The model produces tool-call output but Hermes doesn't parse/deliver it.

**Symptom:** Agent says "model doesn't support function calling" even though vLLM is configured correctly.

**Diagnosis:**
```bash
# Check vLLM flags — tool calling should be enabled here
ps aux | grep vllm | grep -v grep

# Check Hermes config — custom_providers must NOT be empty
grep -A 5 'custom_providers' ~/.hermes/config.yaml
```

**Root cause:** `custom_providers: []` in config.yaml means the custom provider has no endpoint/model definition, so the Hermes gateway can't route tool calls through it.

**Fix:** Populate `custom_providers` with the vLLM endpoint:
```yaml
custom_providers:
  - name: local-vllm
    api_base: http://localhost:8080/v1
    api_key: "not-needed"
```

Then set `provider: custom` and `model: local-vllm/Qwen3.6-27B-AWQ-INT4` (or whatever naming convention the custom provider expects).

## Pipeline-Side vs. Agent-Side Tool Calling

The solo-entrepreneur pipeline and the Hermes agent session are TWO separate consumers of the vLLM endpoint:

| Consumer | Tool calling needed? | How it works |
|----------|---------------------|--------------|
| Pipeline (coder agent) | Yes, internally | Pipeline calls vLLM via `ChatOpenAI` — tool calls are handled by the pipeline's own code |
| Hermes agent session | Yes, for executing tools | Hermes routes tool calls through its provider config — requires `custom_providers` to be populated |

The pipeline can work fine with an empty `custom_providers` because it talks directly to vLLM. The agent session breaks because Hermes is the middleware.
