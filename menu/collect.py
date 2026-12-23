"""Explicitly opt in to fresh Jev calls. Keep the key only in this process."""

import getpass
import os
import sys
import time
from http.client import HTTPException
from pathlib import Path

from paired.collect import post, timestamp
from paired.experiment import RATE, RESERVE, clean

from .design import N, build, encode, plan

LIMIT = 2.90
EXTRA = 16


def collect(folder, send):
    folder.mkdir(exist_ok=False)
    attempts = tokens = 0
    with (folder / "calls.jsonl").open("xb") as log:

        def save(row):
            log.write(encode(row) + b"\n")
            log.flush()
            os.fsync(log.fileno())

        for i, row in enumerate(plan(), 1):
            req, _ = build(row)
            body = encode(req)
            for attempt in range(1, 4):
                if (
                    len(body) > 65536
                    or attempts >= N + EXTRA
                    or (attempts + 1) * RESERVE * RATE / 1e6 > LIMIT
                ):
                    raise RuntimeError("Dispatch limit")
                attempts += 1
                save({"id": i, "attempt": attempt, **row, "start": timestamp(), "request": req})
                try:
                    reply = clean(req, send(body))
                except (
                    RuntimeError,
                    ValueError,
                    KeyError,
                    TypeError,
                    OSError,
                    HTTPException,
                ) as exc:
                    retry = {"HTTP 429", "HTTP 503", "HTTP 529"}
                    code = (
                        str(exc)
                        if type(exc) is RuntimeError and str(exc).startswith("HTTP ")
                        else type(exc).__name__
                    )
                    save({"id": i, "attempt": attempt, "end": timestamp(), "failure": code})
                    if code in retry and attempt < 3:
                        time.sleep(5 * attempt)
                        continue
                    raise RuntimeError("Collection stopped: " + code) from None
                tokens += reply["usage"]["input_tokens"]
                save({"id": i, "attempt": attempt, "end": timestamp(), "response": reply})
                break
            if i == 1 or i % 10 == 0 or i == N:
                print(
                    f"Completed {i}/{N}. Estimated successful-call cost ${tokens * RATE / 1e6:.5f}",
                    flush=True,
                )
    (folder / "complete").write_text(f"{N}\n")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--live":
        sys.exit("Use --live NEW_DIRECTORY to run the experiment")
    target = Path(sys.argv[2])
    if target.exists():
        sys.exit("Use a new destination")
    print("Jev menu experiment | 8 synthetic systems | 608 decisions | api.typesafe.ai")
    print("The key is used in memory only. Nothing will appear when you paste it.")
    key = os.environ.get("TYPESAFE_API_KEY")
    if not key:
        if not sys.stdin.isatty():
            sys.exit("No interactive terminal")
        key = getpass.getpass("TypeSafe API key (hidden, press Return): ").strip()
    if not key or not key.isascii() or not key.isprintable() or any(c.isspace() for c in key):
        sys.exit("No valid key supplied")
    collect(target, lambda body: post(key, body))
    print("Collection complete. You may close this window.")
