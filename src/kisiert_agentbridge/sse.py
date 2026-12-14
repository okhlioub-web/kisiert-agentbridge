"""Encode a validated single response as OpenAI-style SSE."""
import json


def frames(response, include_usage=False):
    entry = response["choices"][0]
    message = entry["message"]
    common = {key: response[key] for key in ("id", "created", "model", "system_fingerprint", "service_tier") if key in response}
    common["object"] = "chat.completion.chunk"
    if include_usage:
        common["usage"] = None
    delta = {key: value for key, value in message.items() if key != "tool_calls" and value is not None}
    if message.get("tool_calls"):
        delta["tool_calls"] = [{**call, "index": index} for index, call in enumerate(message["tool_calls"])]
    choice = {"index": 0, "finish_reason": None, "delta": delta}
    yield {**common, "choices": [choice]}
    end = {"index": 0, "delta": {}, "finish_reason": entry.get("finish_reason")}
    if entry.get("logprobs") is not None:
        end["logprobs"] = entry["logprobs"]
    yield {**common, "choices": [end]}
    if include_usage and response.get("usage") is not None:
        yield {**common, "choices": [], "usage": response["usage"]}


def encode(response, include_usage=False):
    events = ("data: " + json.dumps(frame, ensure_ascii=True) + "\n\n" for frame in frames(response, include_usage))
    return ("".join(events) + "data: [DONE]\n\n").encode("ascii")
