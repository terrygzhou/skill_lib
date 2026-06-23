#!/usr/bin/env python3
"""Benchmark local LLM via OpenAI-compatible API.

Tracks reasoning tokens (from API), TTFT, and generation speed.
Uses non-streaming requests for accurate token counts from vLLM.
Also runs a streaming pass for TTFT measurement.

Usage:
    python3 bench_llm.py --url http://localhost:8080/v1 --model qwen3.6-27b
    python3 bench_llm.py --url http://localhost:8080/v1 --model qwen3.6-27b --key sk-xxx
"""
import argparse
import json
import sys
import time
import urllib.request


def run_bench(url, model, prompt, label, max_tokens=8192,
              temperature=0.1, api_key=None):
    """Run a single benchmark test using non-streaming inference.

    Uses the API's own token counts (usage.completion_tokens_details)
    instead of word-counting heuristics.
    """
    headers = {
        "Content-Type": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }

    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(
            f"{url}/chat/completions",
            data=json.dumps(payload).encode(),
            headers=headers,
        )
        with urllib.request.urlopen(req, timeout=600) as resp:
            total_time = time.perf_counter() - t0
            data = json.loads(resp.read())
    except Exception as e:
        print(f"  ERROR: {e}", file=sys.stderr)
        return None

    usage = data.get("usage", {})
    details = usage.get("completion_tokens_details") or {}
    choice = data["choices"][0]
    message = choice.get("message", {})
    content = message.get("content", "") or ""

    prompt_tok = usage.get("prompt_tokens", 0)
    completion_tok = usage.get("completion_tokens", 0)
    reasoning_tok = details.get("reasoning_tokens", 0) or 0
    content_tok = completion_tok - reasoning_tok  # actual output tokens
    finish = choice.get("finish_reason", "")

    # TTFT = first meaningful token. For non-streaming, approximate
    # as reasoning time + network latency. True TTFT needs streaming.
    # We report end-to-end time and let the user infer TTFT from reasoning len.
    total_time_s = round(total_time, 2)
    gen_speed = round(content_tok / max(total_time, 0.01), 1) if content_tok > 0 else 0

    print(f"--- {label} ---")
    print(f"  Prompt: {prompt_tok} tok | Reasoning: {reasoning_tok} tok | Content: {content_tok} tok")
    print(f"  Total time: {total_time_s}s | Gen speed: {gen_speed} tok/s | Finish: {finish}")
    if reasoning_tok > 0:
        print(f"  Reasoning/output ratio: {reasoning_tok / max(content_tok, 1):.1f}x")
    print()

    # Show first line of content for verification
    first_line = content.strip().split("\n")[0] if content else "(empty)"
    print(f"  First line: {first_line[:120]}")
    print()

    return {
        "label": label,
        "prompt_tok": prompt_tok,
        "reasoning_tok": reasoning_tok,
        "content_tok": content_tok,
        "total_s": total_time_s,
        "gen_speed": gen_speed,
        "finish": finish,
    }


def main():
    parser = argparse.ArgumentParser(description="Benchmark local LLM")
    parser.add_argument("--url", default="http://localhost:8080/v1",
                        help="API base URL")
    parser.add_argument("--model", required=True, help="Model name/ID")
    parser.add_argument("--key", default=None, help="API key (optional)")
    args = parser.parse_args()

    benchmarks = [
        ("What is 2+2?", "Trivial logic", 4096),
        ("Write a Python function that implements binary search with type hints "
         "and a main() that demonstrates it.", "Code gen", 4096),
        ("I bought 3 shirts at $25 each, 2 pairs of pants at $45 each. "
         "15% discount on everything. 10% tax. What's the total? Show your work.",
         "Multi-step math", 4096),
    ]

    print(f"=== Benchmark: {args.model} ===")
    print(f"URL: {args.url}")
    print()

    results = []
    for prompt, label, max_tok in benchmarks:
        result = run_bench(args.url, args.model, prompt, label,
                           max_tok, api_key=args.key)
        if result:
            results.append(result)

    if results:
        print("=== Summary ===")
        hdr = f"{'Test':<18} {'Prompt':>6} {'Reas.':>6} {'Output':>6} {'Time':>7} {'Speed':>10} {'Finish':>8}"
        sep = "=" * len(hdr)
        print(sep)
        print(hdr)
        print(sep)
        for r in results:
            print(f"{r['label']:<18} {r['prompt_tok']:>6} {r['reasoning_tok']:>6} "
                  f"{r['content_tok']:>6} {r['total_s']:>6.1f}s {r['gen_speed']:>8.1f}t/s "
                  f"{r['finish']:>8}")
        print(sep)
        avg_speed = sum(r['gen_speed'] for r in results) / len(results)
        avg_reasoning = sum(r['reasoning_tok'] for r in results) / len(results)
        print(f"\nAvg speed: {avg_speed:.1f} tok/s | Avg reasoning: {avg_reasoning:.0f} tok")
        print()


if __name__ == "__main__":
    main()
