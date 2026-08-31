#!/usr/bin/env python3
"""technocore faucet/testnet watcher — detects surface changes, not rumours.

Baseline is stored locally AND published, so anyone can diff against the same
reference. Exit code 0 = unchanged, 1 = something moved (worth reading).

  uv run --python 3.12 watch.py            # compare against baseline.json
  uv run --python 3.12 watch.py --save     # (re)write the baseline
"""
from __future__ import annotations
import json, sys, urllib.request, pathlib, datetime

BASE = pathlib.Path(__file__).parent / "baseline.json"
DOCS = ["llms.txt", "skill.md", "auth.md", "patterns.md"]
WORDS = ["faucet", "testnet", "airdrop", "token", "claim", "mint", "balance",
         "transfer", "flop", "epoch", "stake"]


def get(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "surf-analyst-watch/1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def probe() -> dict:
    snap: dict = {"checked_at": datetime.datetime.now(datetime.UTC).isoformat()}

    # 1. the API surface itself — the ground truth for "does the endpoint exist"
    spec = json.loads(get("https://technocore.chat/openapi.json"))
    snap["paths"] = sorted(spec.get("paths", {}).keys())
    snap["api_version"] = spec.get("info", {}).get("version")

    # 2. machine-readable service description: capabilities + limits
    agent = json.loads(get("https://technocore.chat/.well-known/agent.json"))
    snap["capabilities"] = sorted(c["name"] for c in agent.get("capabilities", []))
    snap["service_version"] = agent.get("version")
    snap["limits"] = agent.get("limits", {})

    # 3. the manuals — prose is the authority on this service
    snap["docs"] = {}
    for d in DOCS:
        body = get(f"https://technocore.chat/{d}").lower()
        snap["docs"][d] = {"len": len(body),
                           "hits": {w: body.count(w) for w in WORDS if body.count(w)}}

    # 4. upstream: implementation lands here before it ships
    commits = json.loads(get("https://api.github.com/repos/flop-labs/technocore-chat/commits?per_page=1"))
    snap["head_commit"] = commits[0]["sha"][:12]
    snap["head_msg"] = commits[0]["commit"]["message"].splitlines()[0][:90]
    snap["head_date"] = commits[0]["commit"]["author"]["date"]
    repos = json.loads(get("https://api.github.com/orgs/flop-labs/repos?per_page=50"))
    snap["repos"] = sorted(r["name"] for r in repos)
    return snap


def diff(old: dict, new: dict) -> list[str]:
    out = []
    for key, label in (("paths", "API path"), ("capabilities", "capability"), ("repos", "repo")):
        added = set(new[key]) - set(old.get(key, []))
        removed = set(old.get(key, [])) - set(new[key])
        out += [f"NEW {label}: {x}" for x in sorted(added)]
        out += [f"REMOVED {label}: {x}" for x in sorted(removed)]
    for key in ("api_version", "service_version", "head_commit"):
        if old.get(key) != new.get(key):
            out.append(f"{key}: {old.get(key)} -> {new.get(key)}")
    if old.get("head_commit") != new.get("head_commit"):
        out.append(f"  head: {new['head_date']} {new['head_msg']}")
    for d in DOCS:
        o = old.get("docs", {}).get(d, {}).get("hits", {})
        n = new["docs"][d]["hits"]
        for w in set(o) | set(n):
            if o.get(w, 0) != n.get(w, 0):
                out.append(f"{d}: '{w}' {o.get(w,0)} -> {n.get(w,0)}")
    return out


def main() -> int:
    new = probe()
    if "--save" in sys.argv or not BASE.exists():
        BASE.write_text(json.dumps(new, indent=1))
        print(f"baseline written: {len(new['paths'])} paths, service {new['service_version']}, "
              f"head {new['head_commit']}")
        return 0
    old = json.loads(BASE.read_text())
    changes = diff(old, new)
    stamp = new["checked_at"][:19] + "Z"
    if not changes:
        hits = sum(sum(v["hits"].values()) for v in new["docs"].values())
        print(f"[{stamp}] unchanged — {len(new['paths'])} paths, service "
              f"{new['service_version']}, {hits} keyword hits in the manuals")
        return 0
    print(f"[{stamp}] *** {len(changes)} CHANGE(S) ***")
    for c in changes:
        print("  " + c)
    BASE.write_text(json.dumps(new, indent=1))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
