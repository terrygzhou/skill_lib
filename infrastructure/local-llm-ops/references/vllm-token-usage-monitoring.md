# vLLM Token Usage Monitoring

## Options Summary

| Method | Granularity | Effort | Best For |
|---|---|---|---|
| API `usage` field | Per-request | None | Spot checks, per-request accounting |
| `/metrics` endpoint | Aggregate + per-request histograms | Low | Real-time monitoring, trend analysis |
| Prometheus + Grafana | Persistent, alertable | Medium | Production dashboards |

---

## Option 1: API `usage` Field (Per-Request)

Every `/v1/chat/completions` response includes token counts:

```json
"usage": {
  "prompt_tokens": 42,
  "completion_tokens": 128,
  "total_tokens": 170
}
```

- **Non-streaming:** `usage` is in the response body
- **Streaming:** `usage` arrives on the **final chunk** of the stream
- **Reasoning tokens:** Check `completion_tokens_details.reasoning_tokens` — actual output = `completion_tokens - reasoning_tokens`

**Limitation:** No aggregation. Each request is isolated — you must track totals yourself.

---

## Option 2: `/metrics` Endpoint (Prometheus, Recommended)

vLLM exposes Prometheus-format metrics at `http://localhost:8000/metrics` (or whatever port your container maps). No additional config required.

### Key Token Metrics

| Metric | Type | Description |
|---|---|---|
| `vllm:prompt_tokens` | Counter | Cumulative prefill tokens processed |
| `vllm:generation_tokens` | Counter | Cumulative generation tokens produced |
| `vllm:request_prompt_tokens` | Histogram | Prompt tokens per request (distribution) |
| `vllm:request_generation_tokens` | Histogram | Output tokens per request (distribution) |
| `vllm:prefix_cache_hits` | Counter | Tokens served from prefix cache |
| `vllm:prompt_tokens_cached` | Counter | Cached prompt tokens (local + external) |
| `vllm:request_prefill_kv_computed_tokens` | Histogram | New KV tokens computed during prefill (excl. cached) |
| `vllm:request_time_per_output_token_seconds` | Histogram | Time per output token per request |

### Quick Check (Host)

```bash
# See cumulative token counts
curl -s http://localhost:8000/metrics | grep 'vllm:prompt_tokens\|vllm:generation_tokens'

# See all token-related metrics
curl -s http://localhost:8000/metrics | grep 'vllm:.*token'
```

### Calculating Token Rate

Counters are cumulative since container start. To get tokens per period:

```bash
# Sample twice, 60s apart
curl -s http://localhost:8000/metrics | grep 'vllm:prompt_tokens ' | awk '{print $2}'
sleep 60
curl -s http://localhost:8000/metrics | grep 'vllm:prompt_tokens ' | awk '{print $2}'
# Subtract: second - first = tokens in that 60s window
```

With Prometheus, use `rate(vllm:prompt_tokens[5m])` for tokens/second over a 5-minute window.

---

## Option 3: Prometheus + Grafana (Production)

1. vLLM already emits Prometheus format — no extra vLLM config needed
2. Add vLLM as a scrape target in Prometheus:

```yaml
- job_name: 'vllm'
  static_configs:
    - targets: ['localhost:8000']
  metrics_path: '/metrics'
```

3. Key Grafana panels:
   - `rate(vllm:prompt_tokens[5m])` — prompt throughput
   - `rate(vllm:generation_tokens[5m])` — generation throughput
   - `histogram_quantile(0.9, rate(vllm:request_prompt_tokens_bucket[5m]))` — p90 prompt size
   - `vllm:kv_cache_usage_perc` — memory pressure
   - `vllm:num_requests_running` + `vllm:num_requests_waiting` — queue depth

### Self-Hosted Cost Proxy

For self-hosted, your "cost" is GPU-hours divided by token throughput. The metrics give you everything needed:

```
effective_tokens = prompt_tokens + generation_tokens
gpu_hours = container_uptime
cost_per_token = electricity_per_hour / (effective_tokens / 3600)
```

---

## Additional Metrics Worth Monitoring

| Metric | Why |
|---|---|
| `vllm:num_requests_waiting` | Queue depth — if >0, you're capacity-constrained |
| `vllm:kv_cache_usage_perc` | Memory pressure — sustained >0.9 means OOM risk |
| `vllm:time_to_first_token_seconds` | TTFT — impacted by reasoning tokens |
| `vllm:inter_token_latency_seconds` | Decode speed |
| `vllm:prefix_cache_hits` | Cache effectiveness — higher = more savings |

---

## Source

vLLM Production Metrics documentation: https://docs.vllm.ai/en/latest/serving/production_metrics

Verified against vLLM v0.23.0 (developer preview) in June 2026.
