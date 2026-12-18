# CoatBank verification record

Local runs on Windows 11, CPython 3.12.2, Node 22.13.0, Java 25, DynamoDB Local 1.25.1 and Chrome 159.0.8154.108. AWS SAM CLI 1.175.0 used its own environment. The browser used Uvicorn, boto3, Strands Agents 1.12.0 and DynamoDB Local. There was no cloud deployment or hosted inference.

| Evidence | Reproduce from the project root | Scope |
|---|---|---|
| [Full check excerpts](verify.txt) | py -3.12 manage.py verify | Frontend, tests, benchmark, browser, sam validate --lint, sam build and native file repair |
| [Local model](solver.txt) | .venv/Scripts/python -m pytest -qs tests/test_solver.py | Seed 20261217, 4,000 warm insertions, 1,000 post-eviction insertions, 1,000 fresh escalations, 500 tight-bound sequences |
| [Database and tools](checks.txt) | py -3.12 manage.py test | 19 tests. A Starlette test-client dependency emitted a deprecation warning. |
| [Timings](bench.txt) | .venv/Scripts/python -m tests.bench | 40 trials per mode and size. Units and timer boundaries in the main README. |
| [Frontend](frontend.txt) | npm --prefix web run build | TypeScript and production Vite build |
| [Browser](browser.txt) | .venv/Scripts/python -m tests.browser | Separate CoatBankBrowser table, real responses, deliberately dropped reply, injected 401 and offline interval |
| [Packaged handler](linux.txt) | See Linux smoke check below | Offline Linux Python, HTTP API v2 events and Mangum |
| [Recording](recording.txt) | See DEMO_VIDEO_SCRIPT.md | FFprobe streams plus start times and measured voice durations in seconds |

The separate test run saw 27 aggregate internal retries for the ten distinct winners. The full verify run saw 26. Both finished all ten claims with no transient HTTP response. The twenty-way race committed once and returned 19 real conflicts in both runs. Test clients retry only 503, keep the same key and have a 40-second deadline. The controlled pair read one version before either wrote. B was released after A committed. A separate controlled test inserted six real competing commits to exhaust the retry budget. The original key then succeeded and replayed. The missing response tests suppress a success after DynamoDB has committed.

## Browser captures

[Opening](CoatBank-desktop.png) · [Swap](CoatBank-preview.png) · [Delhi](CoatBank-Delhi.png) · [Same jacket](CoatBank-same.png) · [Different jackets](CoatBank-different.png) · [Replay](CoatBank-replay.png) · [390 px phone](CoatBank-phone.png) · [Reduced motion](CoatBank-phone-preview.png) · [Fresh drive](CoatBank-fresh.png)

## Linux smoke check

The first Windows-native SAM resolution pulled pywin32 and failed. An alternate SAM container image fetch was stopped. The working path stages Linux wheels with uv before SAM copies them. SAM's source copier excluded three shared libraries. The packaging command restores them and checks the staged file inventory. Use the finished package after that step.

```powershell
py -3.12 manage.py package
docker run --rm --network none -e AWS_DEFAULT_REGION=ap-south-1 -e AWS_EC2_METADATA_DISABLED=true -v "${PWD}/.aws-sam/CoatBankBuild/CoatBankFunction:/var/task:ro" -v "${PWD}/tests/lambda_smoke.py:/tmp/smoke.py:ro" -w /var/task python:3.12-slim python -B -c "exec(open('/tmp/smoke.py').read())"
```

This checked the built Linux handler on a generic Python image. No SAM local API server, live API Gateway JWT integration, cloud DynamoDB, cloud IAM, Bedrock provider or deployed behavior was tested. Provider errors and a post-commit generation failure were simulated. Registration, student status, public links and submission are outside these checks.
