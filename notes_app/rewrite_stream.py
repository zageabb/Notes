"""Bounded, proposal-only NDJSON bridge. No request context or database writes."""
import json
import re
import time

MAX_OUTPUT = 200_000
MAX_LINE = 1_250_000
MAX_WIRE = 16_000_000


def event(kind, **fields):
    return json.dumps({"type": kind, **fields}, ensure_ascii=True) + "\n"


def normalize_content(value):
    value = value.strip()
    # Only remove an explicit Markdown response wrapper, not a technical block.
    fenced = re.match(r"^```(?:markdown|md)[ \t]*\r?\n(.*?)\r?\n```[ \t]*$", value, flags=re.S | re.I)
    return fenced.group(1) if fenced else value


def rewrite_events(open_response, references, timeout):
    """Parse native Ollama chunks, stop on completion and close on disconnect.

    open_response is a context-manager factory. Only sanitized errors cross
    the browser boundary. Missing completion never becomes a complete draft.
    """
    deadline = time.monotonic() + timeout
    pending = bytearray()
    parts = []
    length = wire = 0
    try:
        with open_response() as response:
            response.raise_for_status()
            for chunk in response.iter_content(chunk_size=256):
                wire += len(chunk)
                if wire > MAX_WIRE or time.monotonic() > deadline:
                    raise ValueError("generation limit")
                pending.extend(chunk)
                while b"\n" in pending:
                    line, _, tail = pending.partition(b"\n")
                    pending = bytearray(tail)
                    if len(line) > MAX_LINE:
                        raise ValueError("line limit")
                    if not line.strip():
                        continue
                    record = json.loads(line)
                    if not isinstance(record, dict) or "error" in record or not isinstance(record.get("done"), bool):
                        raise ValueError("invalid upstream event")
                    delta = record.get("response", "")
                    if not isinstance(delta, str):
                        raise ValueError("invalid delta")
                    length += len(delta.encode("utf-16-le")) // 2
                    if length > MAX_OUTPUT:
                        raise ValueError("output limit")
                    if delta:
                        parts.append(delta)
                        yield event("delta", value=delta)
                    if record["done"]:
                        value = normalize_content("".join(parts))
                        if not value.strip():
                            raise ValueError("empty result")
                        yield event("done", value=value, **references)
                        return
                if len(pending) > MAX_LINE:
                    raise ValueError("line limit")
            raise ValueError("missing completion")
    except Exception:
        yield event("error", message="AI generation did not complete. Review any partial draft or try again.")
