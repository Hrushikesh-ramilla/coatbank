# Reviewed build verification

20 December 2026, Windows 11, Python 3.12.2, Chrome 159.0.8154.108. Application revision `a9fd716`. [Selected local output](reviewed-run.txt) · [Film guide](../demo/reviewed.md) · [Synthetic results](../../web/src/study.json) · [Trade-offs](../../web/src/tradeoffs.json).

## What passed

Run these from the root after setup. Verification uses separate loopback test tables. Hosted GitHub Actions, production identity and deployment were not tested.

```powershell
py -3.12 manage.py verify
.venv/Scripts/python -m tests.size_study --check
.venv/Scripts/python -m tests.tradeoffs --check
.venv/Scripts/python -m tests.messages
.venv/Scripts/ruff check coatbank tests tools
```

The full verification command passed 29 Python tests with one Starlette TestClient deprecation warning. TypeScript, Vite, both Chrome exercises, SAM template lint, SAM build and the 4,047-file package check passed. The second browser run included a 390-pixel layout and two independent browser contexts. The six-order and synthetic reports matched the checked-in JSON. The workflow also checks the trade-off report. No hosted CI result is claimed.

### Contention

| Local run | Workers / client calls | Success | HTTP 409 | Internal retries on winners | HTTP 503 / other errors | Persisted owners | Batch time | Estimated drive size |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Same tag | 20 / 20 | 1 | 19 | 0 | 0 / 0 | 1 | 140 ms | 1,818 B |
| Disjoint | 10 / 10 | 10 | 0 | 28 | 0 / 0 | 10 | 578 ms | 6,527 B |

One synchronized pair required one retry. A separate six-conflict injection exhausted the bounded retries and returned 503. Retrying that key then succeeded and replayed. Forty receipt lookups took 3.981 ms median and 4.554 ms p95. These observations include local machine load. They are not service-level guarantees. The document guard rejects estimates at or above 345,000 bytes. The 1,200-unit caps are input ceilings. History and long manifests can reach the byte guard earlier. Dense solver timings in the README cover 25 and 40 requests.

### Assignment costs

The study uses the original preference distribution, uniform arrival order, seed 20261220, priorities and direct tie-breaks. The original oracle again checked all 10,125 small prefixes. The larger run has no exhaustive oracle. Each drive contributes one final result. Removed pairs count old jacket and request links absent after the next committed planning step. Per-request counts include zeros. A repeated move means at least two lost links for the same request. P95 uses nearest rank. These counts measure plans before pickup.

| Metric | 3,375 small drives | 100 larger drives |
|---|---:|---:|
| Request slots | 10,125 | 2,500 |
| Matched / preferred, CoatBank | 6,957 / 5,367 | 2,352 / 1,909 |
| Matched / preferred, direct urgency then fit | 6,767 / 5,184 | 2,245 / 1,949 |
| Matched / preferred, direct urgency then fewest sizes | 6,795 / 5,168 | 2,297 / 1,931 |
| Removed links / requests moved repeatedly | 358 / 17 | 199 / 14 |
| Per-request p95 / maximum | 0 / 2 | 1 / 3 |
| Standard requests gained / lost against urgency then fit | 152 / 12 | 113 / 6 |
| High / Standard still waiting at the end | 1,660 / 1,508 | 0 / 148 |
| High / Standard never matched during observations | 1,660 / 1,508 | 0 / 148 |
| No compatible size ever arrived | 1,950 | 0 |

The incompatible-supply counts overlap waiting counts. These sequences contain no cancellations or pickup locks. Their effects are tested separately. The horizon is too short to infer starvation. The zero-change and one-change final-offer tests start at the same two-jacket plan and are separate from the full arrival-order policies.

For a trade-off, give High A sizes S/M, High B only S, and Standard C only M. Donate S, M, L. Direct leaves B waiting. CoatBank gives S to B and M to A, leaving C waiting. Both match two. The executable example is in [tests/tradeoffs.py](../../tests/tradeoffs.py).

### Message regression set

[Twenty messages](../../tests/messages.json) were fixed before changing the parser. The previous parser extracted 3 of 8 clear messages and correctly rejected 11 of 12 unclear ones. It drafted one uncertain donation. The current code extracted 8 of 8 and rejected 12 of 12. The updated API regression checks that parsing all 20 and attempting an unconfirmed donation cause **zero writes**. The old path was measured at the parser only, which has no commit operation. This is a development regression set. No general language-accuracy claim follows. Mixed donations need one listed point and separate tags. Ambiguity, unknown words, unsupported sizes or more than 25 units require clarification.

## Audit checklist

| Item | Status and evidence | Film |
|---|---|---|
| Size offers, pickup locks, anonymous appeal | Existing solver checks in tests/test_planning.py, English and Hindi clipboard UI added in Planning.tsx | 0:00–0:41 |
| Priority and protected destinations | Existing tests/test_solver.py and tests/browser.py passed | 0:41 |
| Fixed tag, stop and single cancellation restriction | Fixed for local Fresh and Delhi in custody.py, domain.py and api.py. tests/custody_browser.py uses NORTH and EAST. Single preset retains sample labels. | 0:50–1:09 |
| Partial cuts, increases, unfilled and delivered units, multiple stops | Fixed. tests/test_custody.py covers 20→8, second stop, two carriers, an increase, stock and delivered floor | 0:52 shows 3→1 |
| Reroute, stale plan, wrong actor, duplicate retry, return | Passed tests/test_store.py and tests/custody_browser.py. No feasible extra match leaves stock carried. Receipt is hub-only. | 0:59–1:15 |
| Two hub swaps in original reroute exercise | Existing demonstration still passes tests/browser.py, generalized implementation | Outside video, analogous opening swap at 0:14 |
| Location counts and compact history | Fixed in inventory.py and custody.py. Eight latest transitions per tag retained. A reset replaces the sample. | Counts at 0:56, detailed history outside video |
| Expiry, late timer and custody | Fixed. Only a current uncollected hold can expire. tests/test_custody.py advances server time and retries an old lease after replacement and pickup. | Reservation race 1:22, expiry outside video |
| Independent delivery and discrepancy | Fixed. tests/test_custody.py covers equal counts with different tags, recount and replay. Local roles are simulated identities. | 1:15–1:22 |
| Session scope, authorization and malformed policy | Local Cedar policy parsed at startup. Explicit allow required. tests/test_custody.py checks wrong drive, unconfirmed save, diagnostic errors and wrong carrier. Denials logged separately from inventory. | 1:02–1:09 |
| Version polling and loss of connection | Four-second refresh on local boards, invalidated previews, read-only offline mode. Pending desk replies can be retried in the dialog. Durable offline submission deferred to avoid replaying transfers without current consent. | Outside video |
| Concurrent claims and replay | Confirmed through real DynamoDB Local tests. Receipt lookup precedes business conflict checks. | 1:22–2:03 |
| Message parsing and batch tags | Fixed. tests/messages.py and browser test confirm explicit batches. No local generative model used. | Single message 1:42, batch outside video |
| Local tools and write conditions | Existing direct Strands invocation with Cedar checks and conditional DynamoDB transaction. [Trace](../demo/reviewed-trace.txt) | 2:24–2:46 |
| Phone, keyboard, Hindi and motion | Browser checks passed. Donor copy and selected custody and clarification strings translated. Full navigation and errors remain partly English. | Donor language 0:31 |
| Geographic data and optional services | Deferred. No verified reusable coordinate license established from the [Delhi listing](https://udd.delhi.gov.in/ud/night-shelters). Routes remain simulated. No weather, external tiles, cloud deployment or hosted inference. | Simulated route 1:00 |
| Matching costs and evaluation | Reproduced with both study commands. Paired gains and cost are shown on the larger table. | 2:03–2:24 |
| Publication | Local build, guide and video ready. Public repo, YouTube link, signed-out checks, eligibility and submission remain owner actions. | Outside video |

The film was decoded at 1× through the final frame. All 4,224 frames passed blank-frame checks. The complete audio was reviewed alongside one-second visual samples with selected native-size frames. No subtitles are embedded. The closing narration ends at 174.02 seconds. The 176-second fallback retains SHA-256 `80A7D5BA32781B2A4A657C2F47F468932AE108C4D882AD061209A32F54A38FB2`. The recommended export has SHA-256 `126916BA04E471EF8E46970D22343CD18BA0504C7C77346773BBD10782F44D9C`.
