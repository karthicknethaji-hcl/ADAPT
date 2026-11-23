"""The gateway reads a model reply as a stream of server-sent events (23 Nov 2026). The tests of the
gateway were written with a whole reply as one JSON body. `as_stream` turns such a reply into the
events the API sends for it, so those tests keep their readable fixtures; an error response, and a
body that is not a message, pass through unchanged."""

import json
from typing import Any

import httpx2


def _event(name: str, data: dict[str, Any]) -> str:
    return f"event: {name}\ndata: {json.dumps(data)}\n\n"


def events_of(message: dict[str, Any], *, pieces: int = 1) -> str:
    """The events of one message: start, one block per content block (its text in `pieces` deltas),
    the stop reason with the output tokens, and the end."""
    usage = dict(message.get("usage") or {})
    output_tokens = usage.get("output_tokens", 0)
    start = {**message, "content": [], "stop_reason": None, "stop_sequence": None}
    start["usage"] = {**usage, "output_tokens": 1}
    out = [_event("message_start", {"type": "message_start", "message": start})]
    for index, block in enumerate(message.get("content") or []):
        out.append(
            _event(
                "content_block_start",
                {
                    "type": "content_block_start",
                    "index": index,
                    "content_block": {"type": "text", "text": ""},
                },
            )
        )
        text = str(block.get("text", ""))
        size = max(1, -(-len(text) // pieces)) if text else 1
        for at in range(0, max(len(text), 1), size):
            out.append(
                _event(
                    "content_block_delta",
                    {
                        "type": "content_block_delta",
                        "index": index,
                        "delta": {"type": "text_delta", "text": text[at : at + size]},
                    },
                )
            )
        out.append(_event("content_block_stop", {"type": "content_block_stop", "index": index}))
    out.append(
        _event(
            "message_delta",
            {
                "type": "message_delta",
                "delta": {
                    "stop_reason": message.get("stop_reason"),
                    "stop_sequence": message.get("stop_sequence"),
                },
                "usage": {"output_tokens": output_tokens},
            },
        )
    )
    out.append(_event("message_stop", {"type": "message_stop"}))
    return "".join(out)


def as_stream(response: httpx2.Response, *, pieces: int = 1) -> httpx2.Response:
    """The same reply as a stream of events, when it is a successful message."""
    if response.status_code != 200:
        return response
    try:
        body = json.loads(response.content)
    except ValueError:
        return response
    if (
        not isinstance(body, dict)
        or body.get("type") != "message"
        or not isinstance(body.get("usage"), dict)
    ):
        return response
    headers = {k: v for k, v in response.headers.items() if k.lower() != "content-length"}
    headers["content-type"] = "text/event-stream"
    return httpx2.Response(200, headers=headers, content=events_of(body, pieces=pieces).encode())
