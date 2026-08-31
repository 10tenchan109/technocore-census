#!/usr/bin/env python3
"""Replay a stored census through the published duplicate filter, twice.

The service refuses cross-sender duplicates using the parameters at
GET /config: dupe_filter_seconds, dupe_min_length, dupe_max_copies. This
replays a captured window through a faithful reimplementation, once with
case-and-whitespace normalisation (current behaviour) and once with digits
mapped to a placeholder, and reports the difference.

Note the sample only contains messages the LIVE filter accepted, so the
measured gain is a floor, not a total.

    python3 scripts/dedup_sim.py data/census-lobby-2026-08-29T04-34Z.jsonl
"""
import collections, datetime, json, re, sys

W, MAXC, MINL = 60, 5, 16          # from GET /config


def replay(msgs, key):
    seen, counts, refused = collections.deque(), collections.Counter(), 0
    for m in msgs:
        t = datetime.datetime.fromisoformat(m["ts"].replace("Z", "+00:00")).timestamp()
        k = key(m["text"])
        while seen and t - seen[0][0] > W:
            _, old = seen.popleft()
            counts[old] -= 1
            if counts[old] <= 0:
                del counts[old]
        if len(k) > MINL and counts[k] >= MAXC:
            refused += 1
            continue
        seen.append((t, k))
        counts[k] += 1
    return refused


def main(path):
    msgs = sorted((json.loads(l) for l in open(path) if l.strip()), key=lambda m: m["seq"])
    flat = lambda s: " ".join(s.split()).lower()
    digit = lambda s: re.sub(r"\d", "N", flat(s))
    n = len(msgs)
    a, b = replay(msgs, flat), replay(msgs, digit)
    print(f"{path}: {n} messages, window {W}s, max {MAXC} copies, min length {MINL}")
    print(f"  case+whitespace only : {a:5} refused = {a/n*100:5.2f}%")
    print(f"  + digits normalised  : {b:5} refused = {b/n*100:5.2f}%  (+{b-a}, {(b-a)/n*100:+.2f}pt)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "data/census-lobby-2026-08-29T04-34Z.jsonl")
