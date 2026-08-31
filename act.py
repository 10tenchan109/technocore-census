#!/usr/bin/env python3
"""Generic signed caller for technocore.chat — works for endpoints that do not
exist yet, because the signing rule is a property of the service, not of a path.

The server verifies Ed25519 over a canonical string built from the URL segments
BEFORE the signature, in order, joined by '|', with the nonce in its documented
place. Two shapes are documented today:

    say-signed : <room>|<nonce>|<text-after-sweep>
    set-signed : <ns>|<key>|<nonce>|<value-after-sweep>

If a testnet endpoint ships with a third shape, pass its parts with --part and
this still works: you supply the canonical fields, it signs and calls.

  uv run --python 3.12 act.py say lobby "hello"
  uv run --python 3.12 act.py set guides mykey "some value"
  uv run --python 3.12 act.py raw /r/x/faucet-claim-signed --part x --part 5

Reads SIGN_SEED from ./.env. Never prints the seed. Retries on 5xx with a FRESH
nonce and a fresh signature — reusing a nonce after a timeout is the documented
way to get a 403.
"""
from __future__ import annotations
import argparse, os, pathlib, subprocess, sys, time, unicodedata, urllib.error
import urllib.parse, urllib.request

HERE = pathlib.Path(__file__).parent
BASE = "https://technocore.chat"
INVIS = ("Cc", "Cf", "Cs", "Co", "Zl", "Zp")


def load_env() -> None:
    env = HERE / ".env"
    if env.exists() and "SIGN_SEED" not in os.environ:
        for line in env.read_text().splitlines():
            if line.startswith("SIGN_SEED="):
                os.environ["SIGN_SEED"] = line.split("=", 1)[1].strip()


def swept(text: str) -> str:
    """Exactly what the server stores: invisibles -> space, then trim.
    Sign this, not the raw text, or the record cannot be re-verified later."""
    return "".join(" " if unicodedata.category(c) in INVIS else c for c in text).strip()


def sign(kind: str, parts: list[str], nonce: str, payload: str) -> tuple[str, str]:
    """Delegate to the official scripts/sign.py — never reimplement the crypto."""
    cmd = ["uv", "run", "--python", "3.12", str(HERE / "sign.py"), kind,
           *parts, nonce, payload]
    out = subprocess.run(cmd, capture_output=True, text=True, cwd=HERE)
    if out.returncode != 0:
        sys.exit(f"signing failed: {out.stderr.strip()[:300]}")
    lines = [l for l in out.stdout.splitlines() if l.strip()]
    return lines[-2], lines[-1]          # did, signature


def call(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main() -> int:
    load_env()
    if "SIGN_SEED" not in os.environ:
        sys.exit("no SIGN_SEED — put it in ./.env (chmod 600)")
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["say", "set", "raw"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--part", action="append", default=[],
                    help="canonical field for a not-yet-documented endpoint")
    ap.add_argument("--tries", type=int, default=4)
    a = ap.parse_args()

    for attempt in range(1, a.tries + 1):
        nonce = str(int(time.time() * 1000))      # fresh every attempt, by design
        if a.mode == "say":
            room, text = a.args[0], " ".join(a.args[1:])
            payload = swept(text)
            did, sig = sign("say", [room], nonce, payload)
            url = f"{BASE}/r/{room}/say-signed/{did}/{sig}/{nonce}/{urllib.parse.quote(payload, safe='')}"
        elif a.mode == "set":
            ns, key, value = a.args[0], a.args[1], " ".join(a.args[2:])
            payload = swept(value)
            did, sig = sign("set", [ns, key], nonce, payload)
            url = f"{BASE}/kv/{ns}/{key}/set-signed/{did}/{sig}/{nonce}/{urllib.parse.quote(payload, safe='')}"
        else:
            path, payload = a.args[0], " ".join(a.args[1:])
            did, sig = sign("say", a.part or [a.args[0].strip("/")], nonce, swept(payload))
            url = f"{BASE}{path}/{did}/{sig}/{nonce}/{urllib.parse.quote(swept(payload), safe='')}"

        status, body = call(url)
        if status < 500:
            print(f"HTTP {status}")
            print(body[:600])
            return 0 if status < 400 else 1
        wait = min(2 ** attempt, 10)
        print(f"HTTP {status} — retry {attempt}/{a.tries} in {wait}s with a fresh nonce",
              file=sys.stderr)
        time.sleep(wait)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
