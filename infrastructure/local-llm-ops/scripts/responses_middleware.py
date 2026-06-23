#!/usr/bin/env python3
"""
LiteLLM Responses API Middleware
Translates OpenAI Responses API requests/responses to/from Chat Completions API
so LiteLLM can properly route to vLLM backends.

Usage: python3 responses_middleware.py [--port 8082] [--upstream http://localhost:4002]

Source: /home/terry/workspace/litellm/responses_middleware.py

Session 2026-06-05 patches applied:
- Section 0b: Empty tool placeholder filtering (Codex 400 fix)
- Section 0c: Streaming UnboundLocalError fix (payload init)
- Section 0d: vLLM streaming usage limitation noted
- Added debug logging (CHAT_BODY, UPSTREAM_RESP status)
"""

import asyncio
import json
import sys
import argparse
import traceback
import os
import secrets
from datetime import datetime
from aiohttp import web
import aiohttp

LOG_FILE = "/var/log/middleware.log"

def log(msg):
    try:
        with open(LOG_FILE, "a") as f:
            ts = datetime.now().isoformat()
            line = f"[{ts}] {msg}\n"
            f.write(line)
            f.flush()
            os.fsync(f.fileno())
        sys.stdout.write(line)
        sys.stdout.flush()
    except Exception as e:
        err_line = f"LOG ERROR: {e}\n"
        sys.stderr.write(err_line)
        sys.stderr.flush()


class ResponsesMiddleware:
    """
    Middleware that:
    1. Accepts /v1/responses (OpenAI Responses API)
    2. Translates to /v1/chat/completions format
    3. Forwards to upstream LiteLLM/vLLM
    4. Translates the response back to Responses API format
    """

    def __init__(self, upstream_url: str):
        self.upstream_url = upstream_url.rstrip("/")

    def responses_to_chat(self, body: dict) -> dict:
        """Convert Responses API request to Chat Completions format."""
        log(f"REQ: {body.get('model', '?')} msgs={len(body.get('input', []))}")
        messages = []
        non_system_messages = []
        system_parts = []
        raw_input = body.get("input", [])
        # Handle both string and list formats for input
        if isinstance(raw_input, str):
            raw_input = [{"role": "user", "content": raw_input}]
        elif not isinstance(raw_input, list):
            raw_input = []
        for item in raw_input:
            role = item.get("role", "")
            itype = item.get("type", "")

            # Handle role-based items
            if role == "developer":
                # Responses API uses "developer" role → translate to "system" for Chat Completions
                system_parts.append(item.get("content", ""))
            elif role == "user":
                content = item.get("content", "")
                if isinstance(content, str):
                    non_system_messages.append({"role": "user", "content": content})
                elif isinstance(content, list):
                    parts = []
                    tool_msgs = []
                    for part in content:
                        if part.get("type") == "input_text":
                            parts.append({"type": "text", "text": part["text"]})
                        elif part.get("type") == "input_image":
                            parts.append({
                                "type": "image_url",
                                "image_url": {"url": part["url"]}
                            })
                        elif part.get("type") in ("function_call_output", "tool_result"):
                            call_id = part.get("id", "call_fc")
                            content_val = part.get("output", part.get("content", ""))
                            tool_msgs.append({
                                "role": "tool",
                                "tool_call_id": call_id,
                                "content": content_val
                            })
                    if parts:
                        non_system_messages.append({"role": "user", "content": parts})
                    non_system_messages.extend(tool_msgs)
            elif role == "assistant":
                content = item.get("content")
                if isinstance(content, str):
                    non_system_messages.append({"role": "assistant", "content": content})
                elif isinstance(content, list):
                    parts = []
                    tool_calls = []
                    for part in content:
                        if part.get("type") == "text":
                            parts.append({"type": "text", "text": part["text"]})
                        elif part.get("type") == "function_call":
                            tc_id = part.get("id", "fc")
                            tool_calls.append({
                                "id": f"call_{tc_id}",
                                "type": "function",
                                "function": {
                                    "name": part["name"],
                                    "arguments": part.get("arguments", "{}")
                                }
                            })
                        elif part.get("type") == "code_interpreter":
                            parts.append({"type": "text", "text": f"[code_interpreter]: {part.get('input', '')}"})
                    msg = {"role": "assistant"}
                    if parts:
                        msg["content"] = parts
                    if tool_calls:
                        msg["tool_calls"] = tool_calls
                    non_system_messages.append(msg)
            elif role == "tool":
                non_system_messages.append({
                    "role": "tool",
                    "tool_call_id": item.get("tool_call_id", ""),
                    "content": item.get("content", "")
                })
            # Handle type-based items (standalone tool outputs)
            elif itype in ("function_call_output", "tool_result"):
                non_system_messages.append({
                    "role": "tool",
                    "tool_call_id": item.get("id", ""),
                    "content": item.get("output", item.get("content", ""))
                })
            elif itype == "ResponseCustomToolCallOutputItem":
                non_system_messages.append({
                    "role": "tool",
                    "tool_call_id": item.get("id", ""),
                    "content": item.get("output", "")
                })
            elif itype == "ResponseFunctionToolCallOutputItem":
                non_system_messages.append({
                    "role": "tool",
                    "tool_call_id": item.get("id", ""),
                    "content": item.get("output", "")
                })
            else:
                log(f"UNKNOWN_ITEM: role={role} type={itype}")

        # Handle tools array — filter out empty-name placeholders (Codex sends these)
        tools_chat = []
        for t in body.get("tools", []):
            ttype = t.get("type", "")
            if ttype == "function":
                func = t.get("function", {})
                # Filter out tools with empty names (Codex sends placeholders)
                if func.get("name", ""):
                    tools_chat.append({
                        "type": "function",
                        "function": {
                            "name": func.get("name", ""),
                            "description": func.get("description", ""),
                            "parameters": func.get("parameters", {})
                        }
                    })
            elif ttype == "code_interpreter":
                tools_chat.append({"type": "code_interpreter"})
            elif ttype == "web_search":
                tools_chat.append({"type": "web_search"})

        # Merge all system parts into a single system message at position 0
        messages = non_system_messages
        if system_parts:
            merged_system = "\n\n".join(system_parts)
            messages.insert(0, {"role": "system", "content": merged_system})

        # Map to a model name LiteLLM recognizes
        model = body.get("model", "gpt-4o")
        model_alias = {"qwen3.6-27b": "gpt-4o", "qwen3.6-27b-uncensored-hauhaucs-aggressive-nvfp4": "gpt-4o"}.get(model, model)

        chat = {
            "model": model_alias,
            "messages": messages,
            "stream": body.get("stream", False),
        }

        # Handle tools
        if tools_chat:
            chat["tools"] = tools_chat

        # Handle tool_choice
        tc = body.get("tool_choice")
        if tc:
            tc_type = tc.get("type", "")
            if tc_type == "function":
                chat["tool_choice"] = {
                    "type": "function",
                    "function": {"name": tc["name"]}
                }
            elif tc_type == "auto":
                chat["tool_choice"] = "auto"
            elif tc_type == "required":
                chat["tool_choice"] = "required"
            elif tc_type == "none":
                chat["tool_choice"] = "none"

        # Handle text config
        text_config = body.get("text", {})
        if "max_output_tokens" in text_config:
            chat["max_tokens"] = text_config["max_output_tokens"]
        if "temperature" in body:
            chat["temperature"] = body["temperature"]
        if "top_p" in body:
            chat["top_p"] = body["top_p"]

        # Handle truncation
        truncation = body.get("truncation")
        if truncation:
            if truncation == "auto":
                chat["max_tokens"] = chat.get("max_tokens", 4096)
            elif truncation == "filter":
                chat["max_tokens"] = 4096

        # Handle instructions
        instructions = body.get("instructions")
        if instructions and (not messages or messages[0].get("role") != "system"):
            messages.insert(0, {"role": "system", "content": instructions})
        elif instructions and messages and messages[0].get("role") == "system":
            messages[0]["content"] = instructions

        return chat

    def chat_to_responses(self, chat_response: dict) -> dict:
        """Convert Chat Completions response to Responses API format."""
        choices = chat_response.get("choices", [])
        usage = chat_response.get("usage", {})

        output = []
        for choice in choices:
            msg = choice.get("message", {})
            content = msg.get("content", "")
            tool_calls = msg.get("tool_calls", [])

            output_items = []
            if isinstance(content, str) and content:
                output_items.append({"type": "text", "text": content})
            elif isinstance(content, list):
                for part in content:
                    if part.get("type") == "text":
                        output_items.append({"type": "text", "text": part["text"]})

            for tc in tool_calls:
                fn = tc.get("function", {})
                output_items.append({
                    "type": "function_call",
                    "id": tc.get("id", ""),
                    "name": fn.get("name", ""),
                    "arguments": fn.get("arguments", "{}")
                })

            output.append({
                "id": choice.get("index", 0),
                "role": "assistant",
                "content": output_items,
                "status": "completed",
            })

        response_id = f"resp_{chat_response.get('id', 'unknown')}"

        response = {
            "id": response_id,
            "created_at": chat_response.get("created", 0),
            "status": "completed",
            "object": "response",
            "model": chat_response.get("model", ""),
            "output": output,
            "usage": {
                "input_tokens": usage.get("prompt_tokens", 0),
                "output_tokens": usage.get("completion_tokens", 0),
                "total_tokens": usage.get("total_tokens", 0),
            },
        }

        return response


def build_responses_sse(msg_id, resp_id, text_delta, usage=None, tool_call_delta=None):
    """Build a single SSE event for streaming responses."""
    event = {"type": "response_text_delta", "delta": text_delta}
    line = f"data: {json.dumps(event)}\n"

    # If tool_call_delta is present, emit a response_function_call event
    if tool_call_delta:
        fc_event = {
            "type": "response_function_call",
            "id": tool_call_delta.get("id", ""),
            "name": tool_call_delta.get("name", ""),
            "arguments": tool_call_delta.get("arguments", "{}")
        }
        line += f"data: {json.dumps(fc_event)}\n"

    # If usage is present (non-streaming), include it
    if usage:
        usage_event = {
            "type": "response_usage",
            "input_tokens": usage.get("prompt_tokens", 0),
            "output_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }
        line += f"data: {json.dumps(usage_event)}\n"

    return line


async def handle_responses(request: web.Request) -> web.Response:
    """Handle POST /v1/responses"""
    try:
        body = await request.json()
        log(f"REQ: {body.get('model', '?')} msgs={len(body.get('input', []))}")

        chat_req = app.middleware.responses_to_chat(body)
        log(f"CHAT_REQ: model={chat_req.get('model')} msgs={len(chat_req.get('messages',[]))} stream={chat_req.get('stream')}")
        log(f"CHAT_BODY: {json.dumps(chat_req)}")

        want_stream = chat_req.get("stream", False)
        upstream = app.middleware.upstream_url

        async with aiohttp.ClientSession() as session:
            async with session.post(f"{upstream}/v1/chat/completions", json=chat_req, headers={
                "Content-Type": "application/json",
                "Authorization": request.headers.get("Authorization", ""),
            }) as resp:
                log(f"UPSTREAM_RESP: status={resp.status}")

                if want_stream:
                    response = web.StreamResponse(
                        status=resp.status,
                        headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache", "X-Accel-Buffering": "no-cache"},
                    )
                    await response.prepare(request)

                    msg_id = secrets.token_hex(8)
                    resp_id = secrets.token_hex(8)
                    model_name = chat_req.get("model", "gpt-4o")
                    full_content = ""
                    upstream_usage = {}
                    accumulated_tool_call = None
                    payload = {}

                    async for chunk in resp.content:
                        # vLLM sends SSE lines like: data: {"choices": [...]}
                        # or data: [DONE]
                        text = chunk.decode("utf-8").strip()
                        if text.startswith("data: "):
                            json_str = text[6:]
                            if json_str == "[DONE]":
                                break
                            try:
                                payload = json.loads(json_str)
                            except json.JSONDecodeError:
                                continue

                            for choice in payload.get("choices", []):
                                delta = choice.get("delta", {})
                                text_delta = delta.get("content", "")
                                if text_delta:
                                    full_content += text_delta
                                    sse_line = build_responses_sse(msg_id, resp_id, text_delta)
                                    await response.write(sse_line.encode())

                                # Handle streaming tool calls
                                tc_delta = delta.get("tool_calls")
                                if tc_delta:
                                    for tc in tc_delta:
                                        tc_id = tc.get("id", "")
                                        tc_name = tc.get("function", {}).get("name", "")
                                        tc_args_delta = tc.get("function", {}).get("arguments", "")

                                        if accumulated_tool_call and accumulated_tool_call["id"] == tc_id:
                                            accumulated_tool_call["function"]["arguments"] += tc_args_delta
                                        else:
                                            accumulated_tool_call = {
                                                "id": tc_id,
                                                "type": "function",
                                                "function": {"name": tc_name, "arguments": tc_args_delta}
                                            }

                                        if accumulated_tool_call:
                                            fc_event = {
                                                "type": "response_function_call",
                                                "id": accumulated_tool_call["id"],
                                                "name": accumulated_tool_call["function"]["name"],
                                                "arguments": accumulated_tool_call["function"]["arguments"]
                                            }
                                            sse_line = f"data: {json.dumps(fc_event)}\n"
                                            await response.write(sse_line.encode())

                            # Capture usage from final payload
                            if "usage" in payload:
                                upstream_usage = payload["usage"]

                    # Emit final completed event
                    completed_event = {
                        "type": "response_completed",
                        "response": {
                            "id": resp_id,
                            "status": "completed",
                            "output": [{"type": "message", "role": "assistant", "content": [{"type": "text", "text": full_content}]}],
                            "usage": {
                                "input_tokens": upstream_usage.get("prompt_tokens", 0),
                                "output_tokens": upstream_usage.get("completion_tokens", 0),
                                "total_tokens": upstream_usage.get("total_tokens", 0),
                            }
                        }
                    }
                    await response.write(f"data: {json.dumps(completed_event)}\n".encode())
                    await response.write(b"\n")
                    return response

                else:
                    chat_resp = await resp.json()
                    log(f"CHAT_RESP: {json.dumps(chat_resp)[:1000]}")

                    responses_resp = app.middleware.chat_to_responses(chat_resp)
                    return web.json_response(responses_resp, status=resp.status)

    except Exception as e:
        log(f"MIDDLEWARE ERROR: {e}")
        log(traceback.format_exc())
        return web.json_response(
            {"error": {"message": str(e), "type": "middleware_error"}},
            status=500,
        )


async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({"status": "ok"})


async def handle_chat_completions(request: web.Request) -> web.Response:
    """Proxy POST /v1/chat/completions to upstream."""
    body = await request.json()
    log(f"CHAT_INCOMING: {json.dumps(body)[:1000]}")

    async with aiohttp.ClientSession() as session:
        upstream = f"{app.middleware.upstream_url}/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": request.headers.get("Authorization", ""),
        }
        async with session.post(upstream, json=body, headers=headers) as resp:
            data = await resp.read()
            log(f"CHAT_UPSTREAM_STATUS: {resp.status}")
            return web.Response(body=data, status=resp.status, content_type="application/json")


async def handle_models(request: web.Request) -> web.Response:
    """Proxy /v1/models to upstream."""
    async with aiohttp.ClientSession() as session:
        models_url = f"{app.middleware.upstream_url}/v1/models"
        headers = {
            "Authorization": request.headers.get("Authorization", ""),
        }
        async with session.get(models_url, headers=headers) as resp:
            data = await resp.json()
            return web.json_response(data, status=resp.status)


# App singleton
app = type("App", (), {"middleware": None})()


def create_app(port: int, upstream_url: str) -> web.Application:
    middleware = ResponsesMiddleware(upstream_url)
    app.middleware = middleware

    app_instance = web.Application()
    app_instance.router.add_post("/v1/responses", handle_responses)
    app_instance.router.add_post("/v1/chat/completions", handle_chat_completions)
    app_instance.router.add_get("/health", handle_health)
    app_instance.router.add_get("/v1/models", handle_models)

    async def request_logger(request: web.Request, handler):
        log(f"REQUEST: {request.method} {request.path} query={request.query_string}")
        resp = await handler(request)
        log(f"RESPONSE STATUS: {resp.status}")
        return resp

    app_instance.middlewares.append(web.middleware(request_logger))
    return app_instance


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="LiteLLM Responses API Middleware")
    parser.add_argument("--port", type=int, default=8082, help="Port to listen on")
    parser.add_argument("--upstream", default="http://localhost:4002", help="Upstream LiteLLM URL")
    args = parser.parse_args()

    app_instance = create_app(args.port, args.upstream)
    web.run_app(app_instance, host="0.0.0.0", port=args.port)