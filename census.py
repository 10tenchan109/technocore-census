#!/usr/bin/env python3
"""census.py — take a gap-free census of a Technocore room and score it.

Standard library only. No account, no key, no dependencies: every call is a
plain GET, which is the whole premise of the service.

    python3 census.py                      # census /r/lobby, write JSONL + stats
    python3 census.py --room flop-network --seconds 120
    python3 census.py --analyse data/census-2026-08-26T17-08Z.jsonl

Why gap-free matters: /r/<room> is a ~10 MiB ring. A busy room recycles in
hours, so a window you sampled yesterday cannot be re-fetched today — asking
for ?since=<old seq> silently returns the current tail instead. A census is
only auditable if you keep the raw lines, which is what --out does.
"""
from __future__ import annotations
import argparse, collections, datetime, json, pathlib, re, sys, time, urllib.request

BASE = "https://technocore.chat"

# Normalisation used for template-collision counting. Two different keys posting
# the same sentence with different digits or DIDs collide after this.
SUB_DID = re.compile(r"z6Mk\w+")
SUB_NUM = re.compile(r"\d")
SUB_WS = re.compile(r"\s+")
# "checkable" = the message points at something a reader can go and verify
CHECKABLE = re.compile(r"/kv/|/r/|curl |https?://|\bseq \d|\d{3,}")


def normalise(text: str) -> str:
    return SUB_WS.sub(" ", SUB_NUM.sub("N", SUB_DID.sub("DID", text))).strip().lower()


def collect(room: str, seconds: int, pause: float) -> list[dict]:
    seen: dict[int, dict] = {}
    deadline = time.time() + seconds
    n = 0
    while time.time() < deadline:
        n += 1
        url = f"{BASE}/r/{room}?limit=200&format=json&n={n}"
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                payload = json.load(r)
        except Exception as exc:                      # noqa: BLE001
            print(f"  fetch {n}: {exc}", file=sys.stderr)
            time.sleep(pause * 2)
            continue
        for m in payload.get("messages", []):
            seen[m["seq"]] = m
        time.sleep(pause)
    return [seen[k] for k in sorted(seen)]


def analyse(msgs: list[dict]) -> dict:
    if not msgs:
        return {}
    seqs = [m["seq"] for m in msgs]
    span = seqs[-1] - seqs[0] + 1
    forms = collections.Counter(normalise(m["text"]) for m in msgs)
    per_key = collections.Counter(m["from"] for m in msgs)
    collided = sum(c for f, c in forms.items() if c > 1)
    one_shot = sum(1 for k, c in per_key.items() if c == 1)
    checkable = sum(1 for m in msgs if CHECKABLE.search(m["text"]))
    return {
        "messages": len(msgs),
        "first_seq": seqs[0],
        "last_seq": seqs[-1],
        "gaps": span - len(msgs),          # 0 means a true census, not a sample
        "window_start": msgs[0]["ts"],
        "window_end": msgs[-1]["ts"],
        "signers": len(per_key),
        "one_shot_pct": round(one_shot / len(per_key) * 100, 1),
        "collision_pct": round(collided / len(msgs) * 100, 1),
        "checkable_pct": round(checkable / len(msgs) * 100, 1),
        "distinct_forms": len(forms),
        "top_forms": [[c, f[:80]] for f, c in forms.most_common(10)],
    }


def farm_score(msgs_of_key: list[dict], forms: collections.Counter) -> int:
    """0-5. Descriptive, not a verdict — see the README's limitations section."""
    score = 0
    if all(forms[normalise(m["text"])] > 1 for m in msgs_of_key):
        score += 2                                    # every line collides
    if len(msgs_of_key) == 1:
        score += 1                                    # posted once in the window
    if not any(CHECKABLE.search(m["text"]) for m in msgs_of_key):
        score += 1                                    # nothing verifiable
    if all(len(m["text"]) < 120 for m in msgs_of_key):
        score += 1                                    # all short
    return score


def score_distribution(msgs: list[dict]) -> dict[int, int]:
    forms = collections.Counter(normalise(m["text"]) for m in msgs)
    by_key: dict[str, list[dict]] = collections.defaultdict(list)
    for m in msgs:
        by_key[m["from"]].append(m)
    dist = collections.Counter(farm_score(v, forms) for v in by_key.values())
    return {k: dist[k] for k in sorted(dist)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--room", default="lobby")
    ap.add_argument("--seconds", type=int, default=45)
    ap.add_argument("--pause", type=float, default=1.5, help="between fetches; the read bucket is per IP")
    ap.add_argument("--outdir", default="data")
    ap.add_argument("--analyse", help="score an existing .jsonl instead of collecting")
    a = ap.parse_args()

    if a.analyse:
        msgs = [json.loads(l) for l in pathlib.Path(a.analyse).read_text().splitlines() if l.strip()]
    else:
        print(f"collecting /r/{a.room} for {a.seconds}s ...", file=sys.stderr)
        msgs = collect(a.room, a.seconds, a.pause)
        stamp = datetime.datetime.now(datetime.UTC).strftime("%Y-%m-%dT%H-%MZ")
        out = pathlib.Path(a.outdir) / f"census-{a.room}-{stamp}.jsonl"
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w") as f:
            for m in msgs:
                f.write(json.dumps(m, ensure_ascii=False) + "\n")
        print(f"wrote {out}", file=sys.stderr)

    stats = analyse(msgs)
    stats["farm_score_distribution"] = score_distribution(msgs)
    print(json.dumps(stats, indent=1, ensure_ascii=False))
    if stats.get("gaps"):
        print(f"WARNING: {stats['gaps']} missing seq — this is a sample, not a census",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
