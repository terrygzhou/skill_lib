# lm-eval with vLLM

Running lm-eval (v0.4.x) against a vLLM OpenAI-compatible endpoint for accuracy benchmarks.

## Installation

```bash
python3 -m venv ~/.venvs/lm-eval
source ~/.venvs/lm-eval/bin/activate
pip install 'lm-eval[api]'  # tenacity + tiktoken required
```

## Model Selection for v0.4.x

v0.4+ renamed model backends. For vLLM OpenAI-compatible endpoints:

| Backend | Endpoint | Supports | API Key Required |
|---|---|---|---|
| `local-chat-completions` | `/v1/chat/completions` | Generative tasks only (gsm8k, humaneval, ifeval) — NO loglikelihood | No |
| `local-completions` | `/v1/completions` | **Loglikelihood tasks** (hellaswag, arc_challenge, mmlu) AND generative | No |
| `openai-chat-completions` | `/v1/chat/completions` | Generative tasks only — requires API key | Yes (even dummy) |
| `openai-completions` | `/v1/completions` | Loglikelihood + generative — requires API key | Yes (even dummy) |

**Rule:** Use `local-*` variants with vLLM. Only use `openai-*` variants if the server enforces API key auth.

### Loglikelihood vs. Chat Models

- **`local-chat-completions`** only supports `generate_until` — no loglikelihood. Cannot run hellaswag, arc_challenge, mmlu, or any multiple-choice task that scores continuations.
- **`local-completions`** (using `/v1/completions` endpoint) supports loglikelihood. Required for hellaswag, arc_challenge, mmlu, etc.
- vLLM serves both endpoints — always prefer `local-completions` when you need loglikelihood tasks.

### ⚠️ `--apply_chat_template` Required for Some Task Types

Contrary to the `openai-chat-completions` docs, `local-chat-completions` DOES require `--apply_chat_template` when the task does not pre-format messages. Without it, tasks like `arc_challenge_chat` fail:

```
AssertionError: LocalChatCompletion expects messages as list[dict].
If you see this error, ensure --apply_chat_template is set or upstream code formats messages correctly.
```

**Always include `--apply_chat_template` when running chat-based tasks:**

```bash
lm-eval run \
  --model local-chat-completions \
  --model_args base_url=http://<host>:8080/v1/chat/completions,tokenizer=<HF-model> \
  --tasks arc_challenge_chat \
  --apply_chat_template \
  --limit 20
```

You may also see: `Cannot determine EOS string to pass to stop sequence. Manually set by passing 'eos_string' to model_args.` — this is a warning, not fatal.

### Running on Tight VRAM (27B NVFP4 on 32GB)

**The 27B NVFP4 variant leaves only ~1.26 GiB free on a 32 GB RTX 5090.** Simple chat requests work, but lm-eval tasks requiring prefill of longer contexts (ARC, MMLU, HellaSwag) can trigger CUDA OOM:

```
torch.OutOfMemoryError: Tried to allocate 1.53 GiB.
GPU 0 has a total capacity of 31.36 GiB of which 1.26 GiB is free.
```

**Symptoms:**
- `ConnectionResetError: [Errno 104] Connection reset by peer` on the POST request — vLLM silently OOM'd
- Container enters infinite restart loop (unlimited `restart: on-failure`)

**Proactive mitigations before running lm-eval:**
1. Add `--gpu-memory-utilization 0.85` to vLLM args to reserve ~2 GiB headroom
2. Add `--enforce-eager` to disable CUDA graphs and free ~1.5 GiB
3. Reduce `--max-model-len` from 110K to 32K to shrink KV cache reservation
4. Test with `--limit 10` before running full benchmarks
5. Switch to the AWQ-INT4 variant (smaller memory footprint) if available

**Recovery from OOM crash loop:**
```bash
# Container may show as dead or in restart loop
docker stop vllm-coding 2>/dev/null && docker rm vllm-coding 2>/dev/null
# Verify GPU memory is free
nvidia-smi --query-gpu=memory.free --format=csv,noheader
# Recreate with reduced memory flags (edit compose file first)
# OR start with safer flags in command override
```

## CLI Arguments

### Generative Tasks (gsm8k, humaneval, ifeval)

```bash
lm-eval run \
  --model local-chat-completions \
  --model_args model=Qwen3.6-27B-AWQ-INT4,base_url=http://<host>:8080/v1/chat/completions \
  --tasks gsm8k \
  --num_fewshot 5 \
  --output_path ~/workspace/lm-eval-results/Qwen3.6-27B-AWQ-INT4 \
  --seed 42 \
  --log_samples
```

### Loglikelihood Tasks (hellaswag, arc_challenge, mmlu)

```bash
lm-eval run \
  --model local-completions \
  --model_args model=Qwen3.6-27B-AWQ-INT4,base_url=http://<host>:8080/v1/completions \
  --tasks hellaswag,arc_challenge \
  --output_path ~/workspace/lm-eval-results/Qwen3.6-27B-AWQ-INT4 \
  --seed 42 \
  --log_samples
```

### Discover Model Name from vLLM

Before running, confirm the exact model ID the server exposes:

```bash
curl -s http://<host>:8080/v1/models | python3 -c "import sys,json;[print(m['id']) for m in json.load(sys.stdin)['data']]"
```

The model name must match this exactly — vLLM uses it as the `model` field in API requests.

### Critical Details

| Detail | Why |
|---|---|
| `model=` not `pretrained=` | v0.4.x accepts both but `model=` is more reliable with local-* variants |
| Full `base_url` path including version | lm-eval POSTs directly to `self.base_url` — does NOT append `/chat/completions` or `/completions` |
| `--seed 42` | Sets random seeds for python, numpy, torch, fewshot. Defaults to `0,1234,1234,1234` |
| `--log_samples` | Saves all model outputs + documents for post-hoc analysis. Pair with `--output_path` |
| Tasks as comma-separated | `--tasks hellaswag,arc_challenge` runs both in one invocation |
| Output path as directory | Ends with model name subdir; lm-eval auto-creates timestamped result files inside |
| `--apply_chat_template` | Required for `local-chat-completions` when task doesn't pre-format messages (e.g. `arc_challenge_chat`). Add it proactively. |
| No `OPENAI_API_KEY` needed | `local-*` variants skip the API key check entirely |

## Reasoning Model Gotcha

**Qwen3.x / DeepSeek models with `--reasoning-parser` enabled return `content=null`.**

The actual answer lives in `message.reasoning` field. lm-eval reads `message.content` → gets null → fills with placeholder → 0% accuracy.

### Fix: Disable Reasoning Server-Side

Per-request params like `{"thinking": {"type": "disabled"}}` are **ignored**. Remove `--reasoning-parser <name>` from vLLM args and restart.

After restart, model returns real content and lm-eval can grade.

## Recommended Task List

| Task | Type | Samples | Model Type | Notes |
|---|---|---|---|---|
| `gsm8k` | Math, 5-shot | ~1300 | `local-chat-completions` / `local-completions` | Generates answer then extracts. Qwen scored 0% if reasoning enabled |
| `hellaswag` | Commonsense (loglikelihood) | ~10K | `local-completions` only | Scores next-token probability. Chat models cannot run |
| `arc_challenge` | Science (loglikelihood) | ~1.2K | `local-completions` only | 25-shot default in lm-eval. Chat models cannot run |
| `mmlu` | Knowledge (loglikelihood) | ~14K | `local-completions` only | Largest single task. Chat models cannot run |
| `humaneval` | Code gen | 164 | `local-chat-completions` / `local-completions` | Small, fast to run |
| `ifeval` | Instruction following | ~500 | `local-chat-completions` / `local-completions` | Tests format compliance |

## Running Multiple Tasks

Pass tasks as comma-separated or space-separated:

```bash
# Both are equivalent
lm-eval run ... --tasks hellaswag,arc_challenge
lm-eval run ... --tasks hellaswag arc_challenge
```

Results are combined in one output file under the `--output_path` directory.

## Long-Running Evaluations

HellaSwag (~10K examples) + ARC Challenge (~1.2K examples) on a 27B model via vLLM can take significant time. Use background mode with notification:

```bash
# Inside Hermes: terminal(background=True, notify_on_complete=True)
source ~/.venvs/lm-eval/bin/activate
lm-eval run \
  --model local-completions \
  --model_args model=Qwen3.6-27B-AWQ-INT4,base_url=http://<host>:8080/v1/completions \
  --tasks hellaswag,arc_challenge \
  --output_path ~/workspace/lm-eval-results/Qwen3.6-27B-AWQ-INT4 \
  --seed 42 \
  --log_samples 2>&1
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| "Loglikelihood is not supported for chat completions" | Use `local-completions` (not `local-chat-completions`) for loglikelihood tasks |
| "API returned null content" | Reasoning model enabled. Remove `--reasoning-parser` from vLLM args and restart |
| 404 on base_url | Include full path: `/v1/chat/completions` or `/v1/completions` |
| "API key not found" | Use `local-*` variants instead of `openai-*` |
| "--apply_chat_template" assertion error | Only applies to `openai-chat-completions`. Switch to `local-chat-completions` |
| Model name mismatch / hangs | Check exact name from `/v1/models` endpoint. Must match the server's exposed ID |
