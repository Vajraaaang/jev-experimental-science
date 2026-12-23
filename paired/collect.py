"""Explicit live collection only. Keep authentication out of the study artifacts."""

import getpass
import json
import os
import ssl
import sys
import time
from datetime import UTC, datetime
from http.client import HTTPException, HTTPSConnection
from pathlib import Path

from .experiment import LIMIT, MAX_CALLS, RATE, RESERVE, clean, run, wire


def timestamp():
    return datetime.now(UTC).isoformat()


def post(key, body):
    ctx = ssl.create_default_context()
    if not ctx.get_ca_certs() and Path("/etc/ssl/cert.pem").exists():
        ctx.load_verify_locations(cafile="/etc/ssl/cert.pem")
    conn = HTTPSConnection("api.typesafe.ai", timeout=30, context=ctx)
    try:
        conn.request(
            "POST",
            "/v1/systemone",
            body,
            {"Content-Type": "application/json", "Authorization": "Bearer " + key},
        )
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"HTTP {res.status}")
        data = res.read(262145)
        if len(data) > 262144:
            raise ValueError("Oversize response")
        return json.loads(data)
    finally:
        conn.close()


def collect(folder, send):
    folder.mkdir(exist_ok=False)
    attempts = 0
    tokens = 0
    with (folder / "calls.jsonl").open("xb") as log:

        def record(row):
            log.write(wire(row) + b"\n")
            log.flush()
            os.fsync(log.fileno())

        def dispatch(meta, req):
            nonlocal attempts, tokens
            body = wire(req)
            if (
                attempts >= MAX_CALLS
                or len(body) > 65536
                or (tokens + RESERVE) * RATE / 1e6 > LIMIT
            ):
                raise RuntimeError("Dispatch limit")
            attempts += 1
            record({"id": attempts, **meta, "start": timestamp(), "request": req})
            start = time.monotonic()
            try:
                reply = clean(req, send(body))
            except (RuntimeError, ValueError, KeyError, TypeError, OSError, HTTPException) as exc:
                code = (
                    str(exc)
                    if type(exc) is RuntimeError and str(exc).startswith("HTTP ")
                    else type(exc).__name__
                )
                record({"id": attempts, "failure": code, "end": timestamp()})
                raise RuntimeError("Collection stopped, " + code) from None
            tokens += reply["usage"]["input_tokens"]
            record(
                {
                    "id": attempts,
                    "response": reply,
                    "end": timestamp(),
                    "seconds": time.monotonic() - start,
                }
            )
            print(
                attempts,
                *meta.values(),
                f"cumulative estimate ${tokens * RATE / 1e6:.6f}",
                flush=True,
            )
            return attempts, reply

        traces = run(dispatch)
    (folder / "traces.json").write_bytes(wire(traces) + b"\n")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--live":
        sys.exit("Explicit live run requires --live NEW_DIRECTORY")
    dest = Path(sys.argv[2])
    if dest.exists():
        sys.exit("Use a new destination")
    print("Jev 1.14 paired study | 8 systems | 2 prompts | up to 160 API calls")
    print("Only synthetic requests will be sent to api.typesafe.ai. No key is saved.")
    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        if not sys.stdin.isatty():
            sys.exit("No interactive terminal")
        key = getpass.getpass("TypeSafe API key (hidden, press Return): ").strip()
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        sys.exit("No valid key supplied")
    collect(dest, lambda body: post(key, body))
    print("Collection complete. You may close this window.")
