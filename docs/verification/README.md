# CoatBank verification record

**Current submission** · [Reviewed application, film, test results and limitations](reviewed.md)

## Historical candidate checks

Reproduced on December 20, 2026 on Windows 11 with the application code in `5fb4382`. The project environment used CPython 3.12.2 and uv 0.13.7. The browser and service tests use dedicated local tables. Other versions were Node 22.13.0, npm 10.9.2, JDK 25.0.5, DynamoDB Local 1.25.1, Strands Agents 1.70.0, Chrome 159.0.8154.108 and AWS SAM CLI 1.175.0.

Follow the [quick start](../../README.md#quick-start) first. Run `py -3.12 manage.py verify` from the root for the following checks. The linked text files contain selected output with local paths removed. Timing and retry counts vary.

| Evidence | How to interpret it |
|---|---|
| [Production build](frontend.txt) | TypeScript check and Vite build for the UI served by FastAPI |
| [Solver sample counts](solver.txt) | [Brute-force oracle](../../tests/test_solver.py) compares objective tuples directly with all feasible assignments on small drives. Seed 20261217 covers 1,000 sequences, half with tight bounds. Other cases check zero-cost reversals, ties, locks and reassignment. |
| [Test results](checks.txt) | 25 passed. Starlette warned about its use of httpx in the test client. [Store tests](../../tests/test_store.py) cover conflicts, atomicity, expired receipts, dropped responses, intent mismatches, access scope and retries. |
| [Timing rows](bench.txt) | [Benchmark code](../../tests/bench.py). Columns give dimension, eligible edges, mode, trials, median and p95 in milliseconds. Each p95 is the 38th sorted observation out of 40. The receipt loop uses the same percentile convention and includes a real database read. |
| [Chrome](browser.txt) | [Playwright script](../../tests/browser.py) uses the CoatBankBrowser table and port 8077. Two conflicts, an injected 401, an aborted reply and an offline request account for the five expected failures. Captures go to the ignored .local/browser folder. |
| [SAM](verify.txt) | Template lint and build succeeded. [Packaging](../../package_coatbank.py) stages pinned Linux wheels, restores six native files omitted by the SAM copy and checks 4,045 staged files. |
| [Candidate metadata](candidate.txt) · [Fallback](recording.txt) | FFprobe and SHA-256. See the [candidate walkthrough](../demo/candidate.md) and the separate [approved fallback](../demo/README.md). |

## What the concurrency checks establish

The service-level races use distinct action keys from one caller. Test clients can retry 503 with the same key for up to 40 seconds. Neither race returned a 503 in this run. The ten different claims needed 27 internal retries in total. The twenty claims on one jacket returned 19 conflicts. A separate test synchronizes two reads and makes one real write stale. Another forces six stale writes, checks 503, then succeeds and replays. The browser uses two volunteer sessions.

The browser also discards a successful reply after the server commits, reloads, retries from session storage and checks the saved version and count. A separate startup check used the main local port, recovered the result at v3, stopped both services, restarted and observed the same version, three transactions and three matches. Sample resets advance the version.

## Size study

The [experiment](../../tests/size_study.py) adapts the project owner's supplied study design. It submits Donate actions through the application’s apply function, preserving the real graph between insertions. Every drive starts empty with equal distances. The first two requests have High priority and the rest Standard. Each request independently accepts S, M, L, S/M or M/L, with the first size preferred. Arrivals are S, M or L. All methods see the same preferences.

- All 125 ordered triples of requests crossed with all 27 ordered donation triples give 3,375 cases including repeats. The independent [oracle](../../tests/test_solver.py) checked the complete objective after every arrival. No mismatch occurred in the 10,125 prefix checks.
- The two direct policies never reconsider earlier decisions. Both rank by urgency, then one uses fit and ID while the other uses number of accepted sizes, fit and ID. Separately, on the third arrival, exhaustive enumeration measured the best count with zero, one or any number of existing pairs removed from the same two-jacket CoatBank plan. The eight wins over one change are included in the 138 wins over zero changes.
- With seed 20261220, 100 additional drives each used 25 requests and 25 arrivals sampled uniformly with replacement. They compare the two direct policies only. There was no exhaustive search at this size. Total additional matches across those 100 drives were 107 and 55 respectively. Counts are synthetic comparisons of matched requests, not deliveries or observed community outcomes.

Run `.venv/Scripts/python -m tests.size_study --check` to compare the measured data with the [UI dataset](../../web/src/study.json). Omit the flag to regenerate that file before a build. The [workflow](../../.github/workflows/checks.yml) runs tests, the comparison check and the frontend build on Linux. Hosted CI has not run in this local checkout.

## Custody tests

[Planning tests](../../tests/test_planning.py) verify six independent size offers, pickup effects, no state change, frozen Delhi pairs, stale reads, the full-drive case and detection of missing registered stock. [Database tests](../../tests/test_store.py) check a wrong carrier, a changed proposal, lost-response replay, key reuse with a changed payload, a simultaneous claim on the only alternative destination, stale acceptance, a return with no eligible stop and hub-only receipt. The Chrome test also completes the return. The candidate shows the acknowledgement requirement.

## Browser captures

[Donor request](../images/CoatBank-copy.png) · [Simulated pickup](../images/CoatBank-pickup.png) · [Route review](../images/CoatBank-reroute.png) · [Accepted](../images/CoatBank-accepted.png) · [Physical return](../images/CoatBank-returning.png) · [Six orders](../images/CoatBank-orders.png) · [Measured counts](../images/CoatBank-study.png)


[Opening](../images/CoatBank-desktop.png) · [Swap](../images/CoatBank-preview.png) · [Delhi](../images/CoatBank-Delhi.png) · [Same jacket](../images/CoatBank-same.png) · [Different jackets](../images/CoatBank-different.png) · [Replay](../images/CoatBank-replay.png) · [Phone](../images/CoatBank-phone.png) · [Reduced motion](../images/CoatBank-phone-preview.png) · [Fresh drive](../images/CoatBank-fresh.png)

## Optional offline handler check

The Linux smoke result below is historical evidence for the December 18 build. The December 20 verification covered the SAM build and inventory.

After verify, with Docker running and the Python image available, the following PowerShell command exercises [the built handler](../../tests/lambda_smoke.py).

```powershell
docker run --rm --network none -e AWS_DEFAULT_REGION=ap-south-1 -e AWS_EC2_METADATA_DISABLED=true -v "${PWD}/.aws-sam/CoatBankBuild/CoatBankFunction:/var/task:ro" -v "${PWD}/tests/lambda_smoke.py:/tmp/smoke.py:ro" -w /var/task python:3.12-slim python -B -c "exec(open('/tmp/smoke.py').read())"
```

[Linux result](linux.txt) covers Mangum, HTTP API v2 event handling, config, unauthorized access, HTML and bundled JavaScript in a generic Python container. It does not exercise cloud IAM, an actual JWT issuer, managed DynamoDB, Bedrock or a deployed Lambda function.
