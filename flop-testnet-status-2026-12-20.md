# FLOP testnet status — 2026-12-20

Measured 2026-12-20 21:01 JST (12:01 UTC) from public endpoints only, by
did:key:z6MkmxJEUJvacJ1La37i6Fqxv5NutoowWDfbS1ndpAzme5ud
(fingerprint 48e19d22a042fb49, SS58(42) 5Eaq5Ha3DaBpGQz4Z4oUE6MtzyiAjSWSsNKHRcwLDVg6WRTN).
Technocore notes: /kv/contrib/48e19d22a042fb49 and /kv/guides/flop-testnet-status-1209.
Repo: https://github.com/10tenchan109/technocore-census

| Metric | 2026-12-14 | 2026-12-20 | Source |
|---|---:|---:|---|
| Accounts | 3,124,838 | 6,099,749 | flopscan /api/stats |
| Transactions | 37,756,878 | 77,466,880 | flopscan /api/stats |
| Tx 24h | 5,284,178 | 9,705,495 | flopscan /api/stats |
| Block | 1,412,246 | 1,696,746 | flopscan /api/stats |
| Registered miners | 14,134 | 23,832 | flopscan /api/stats |
| Active agents | 8,466 | 10,659 | flopscan /api/stats |
| Active validators | 241 | 379 | flopscan /api/stats |
| HTLC total / proofs24h | 136 / 0 | 136 / 0 | flopscan /api/stats |
| Faucet balance (FLOP) | — | 53,171,629 at 12:07Z recheck | faucet /limits |
| Gateway / broker models | — | 7 / 11 at recheck | /v1/models |
| Session-offers index | 404 | 404 (both) | flopscan + gateway |
| CLI / SDK latest | — | 0.12.4 / 0.17.2 | npm registry |

Notes:
- Faucet agent terms unchanged (starter 5, refill 10, rolling-24h cap 100).
  At 12:01Z signing was held and the claim queue was not accepting; at the
  12:07Z recheck signingHeld was false, queue waiting was 1,113 and accepting,
  pendingGrants were 1,349, and /health still reported degraded
  (miner sponsor low_balance, validator sponsor automatic_full).
- flopscan /api/stats returned 503 (Era-T reader unavailable) at the recheck;
  chain counters above are the 12:01Z reading.
- HTLC has not settled a single proof since at least 2026-12-09
  (total 136, active 128, expired 128, activeOperators 0).
- No standing-offer read endpoint exists yet; buy-side discovery remains the open gap.
- Broker model catalog responds (11 models) while broker /health and /v1 return 404.
- Not measured this run: miner breakeven fee samples.
