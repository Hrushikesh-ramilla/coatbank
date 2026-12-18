# CoatBank verification record

Reproduced on December 18, 2026 in an isolated Windows 11 checkout at code revision `2e7c675`. The system launcher used Python 3.12.2. uv 0.13.7 selected CPython 3.12.14 for the app. Other versions were Node 22.13.0, npm 10.9.2, JDK 25.0.5, DynamoDB Local 1.25.1, Strands Agents 1.70.0, Chrome 159.0.8154.108 and AWS SAM CLI 1.175.0.

Follow the [quick start](../../README.md#quick-start) first. Run `py -3.12 manage.py verify` from the root for the following checks. The linked text files contain selected output with local paths removed. Timing and retry counts vary.

| Evidence | How to interpret it |
|---|---|
| [Production build](frontend.txt) | TypeScript check and Vite build for the UI served by FastAPI |
| [Solver sample counts](solver.txt) | [Brute-force oracle](../../tests/test_solver.py) compares objective tuples directly with all feasible assignments on small drives. Seed 20261217 covers 1,000 sequences, half with tight bounds. Other cases check zero-cost reversals, ties, locks and reassignment. |
| [Test results](checks.txt) | 20 passed. Starlette warned about its use of httpx in the test client. [Store tests](../../tests/test_store.py) cover conflicts, atomicity, expired receipts, dropped responses, intent mismatches, access scope and retries. |
| [Timing rows](bench.txt) | [Benchmark code](../../tests/bench.py). Columns give dimension, eligible edges, mode, trials, median and p95 in milliseconds. Each p95 is the 38th sorted observation out of 40. The receipt loop uses the same percentile convention and includes a real database read. |
| [Chrome](browser.txt) | [Playwright script](../../tests/browser.py) uses the CoatBankBrowser table and port 8077. Two conflicts, an injected 401, an aborted reply and an offline request account for the five expected failures. Captures go to the ignored .local/browser folder. |
| [SAM](verify.txt) | Template lint and build succeeded. [Packaging](../../package_coatbank.py) stages pinned Linux wheels, restores six native files omitted by the SAM copy and checks 4,042 staged files. |
| [Recording metadata](recording.txt) | Separate read-only FFprobe and SHA-256 check of the approved MP4. See the [timeline and execution trace](../demo/README.md). |

## What the concurrency checks establish

The service-level races use distinct action keys from one caller. Test clients can retry 503 with the same key for up to 40 seconds. Neither race returned a 503 in this run. The ten different claims needed 27 internal retries in total. The twenty claims on one jacket returned 19 conflicts. A separate test synchronizes two reads and makes one real write stale. Another forces six stale writes, checks 503, then succeeds and replays. The browser uses two volunteer sessions.

The browser also discards a successful reply after the server commits, reloads, retries from session storage and checks the saved version and count. A separate startup check used the main local port, recovered the result at v3, stopped both services, restarted and observed the same version, three transactions and three matches. Sample resets advance the version.

## Browser captures

[Opening](../images/CoatBank-desktop.png) · [Swap](../images/CoatBank-preview.png) · [Delhi](../images/CoatBank-Delhi.png) · [Same jacket](../images/CoatBank-same.png) · [Different jackets](../images/CoatBank-different.png) · [Replay](../images/CoatBank-replay.png) · [Phone](../images/CoatBank-phone.png) · [Reduced motion](../images/CoatBank-phone-preview.png) · [Fresh drive](../images/CoatBank-fresh.png)

## Optional offline handler check

After verify, with Docker running and the Python image available, the following PowerShell command exercises [the built handler](../../tests/lambda_smoke.py).

```powershell
docker run --rm --network none -e AWS_DEFAULT_REGION=ap-south-1 -e AWS_EC2_METADATA_DISABLED=true -v "${PWD}/.aws-sam/CoatBankBuild/CoatBankFunction:/var/task:ro" -v "${PWD}/tests/lambda_smoke.py:/tmp/smoke.py:ro" -w /var/task python:3.12-slim python -B -c "exec(open('/tmp/smoke.py').read())"
```

[Linux result](linux.txt) covers Mangum, HTTP API v2 event handling, config, unauthorized access, HTML and bundled JavaScript in a generic Python container. It does not exercise cloud IAM, an actual JWT issuer, managed DynamoDB, Bedrock or a deployed Lambda function.
