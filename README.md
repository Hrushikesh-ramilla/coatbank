# CoatBank

A student volunteer has a large jacket. The last waiting request accepts only small. Should the volunteer take it?

![CoatBank desktop sample](evidence/CoatBank-desktop.png)

## Run on your machine

Use Python 3.12, uv, Node 22.13 or newer with npm, Java 17 or newer and Chrome. Start in the project root. The first run downloads dependencies and the official [DynamoDB Local JAR](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html). No AWS account is needed for this path.

```powershell
py -3.12 manage.py up
```

Open [CoatBank](http://127.0.0.1:8076). Use an ordinary terminal outside any active virtual environment so the launcher can create and sync its own .venv. Mac and Linux users can use Make with Python 3.12. If Chrome is unavailable, install Chromium with the project interpreter and `-m playwright install chromium`.

| Make | Windows PowerShell | Purpose |
|---|---|---|
| make up | py -3.12 manage.py up | Build the frontend and start both local processes |
| make seed | py -3.12 manage.py seed | Create only missing drives |
| make reset | py -3.12 manage.py reset | Replace the three fictional samples, keep Fresh drive |
| make test | py -3.12 manage.py test | Solver, service and DynamoDB Local checks |
| make verify | py -3.12 manage.py verify | Add build, benchmarks, browser and SAM checks |
| make package | py -3.12 manage.py package | Prepare the Linux package and check SAM locally |
| make deploy | py -3.12 manage.py deploy | Guided paid AWS deployment, only after approval |
| make teardown | py -3.12 manage.py teardown | Stop local servers and keep the database |

Local FastAPI runs under Uvicorn on 127.0.0.1:8076 and uses boto3 with dummy keys and http://127.0.0.1:8765. The official JAR uses a shared database under .local. Keep its port behind a firewall on a trusted development machine. It has no production security. Use one app process. The demo issues temporary local credentials to two fictional volunteers. Anyone with local access can use both. Keep real names, phone numbers, health data and real beneficiaries out of these examples. See .env.example for the process environment. No .env loader or AWS login is required.

Logs are in .local/api.log and .local/db.log. Restart after backend changes with teardown and up. For frontend development use `npm --prefix web run dev` alongside the API. The Vite proxy keeps the same API paths. Reset sample writes a new version. The button does not delete older receipts. Fresh drive is a separate persistent drive. It starts empty on first use.

## Five-minute walkthrough

1. Open Three jackets. S fits A, M fits B and C waits. All distances are zero. A and B have High priority and explicitly accept M and L respectively with penalty 1. C is Standard and accepts only S. Preview L, then confirm. Follow L to B, M to A and S to C. Reload to verify. The plan now covers three requests. Nothing has been delivered.
2. Reset. Preview XL and cancel. Claim CB-001 for A. Preview L again. A's small cannot move. Mark the in-transit jacket delivered using Deliver.
3. In Delhi winter drive, make R21 critical. CB-005 moves from R05. Five still wait, and two destinations stay protected. The list separates plans from transit and delivery.
4. In Two volunteers try the same jacket, then different jackets. Each column uses a separate session. Expand the transaction evidence to see actual successful writes and retries. A suggestion is another available packing task. Only a volunteer can claim it.
5. In Fresh drive, add a request. Enter an anonymous slot ID and only sizes that are acceptable. One tap adds a penalty of 1, two add 2, three remove that size. Each shelter slot needs a separate ID. Try English / Hinglish intake with “Kashmere Gate pe 1 L jacket aaya hai”. Check one jacket, size L and the point. Enter the physical tag, preview, confirm, claim and deliver. Reuse the same tag only for the same physical jacket.

## How the parts fit

```mermaid
flowchart LR
  Browser[React + TypeScript + Tailwind] --> Local[Uvicorn on loopback]
  Browser --> Gateway[HTTP API + JWT]
  Gateway --> Lambda[Lambda + Mangum]
  Local --> API[FastAPI + Pydantic]
  Lambda --> API
  API --> Draft[Local rules or Strands + Bedrock draft]
  API --> Tool[Confirmed Strands tools]
  Tool --> Service[Mutation service]
  API --> Service
  Service --> Solver[Exact matching and disposable cache]
  Service --> DB[(CoatBank DynamoDB via boto3)]
```

The server checks drive access before reading receipts or accepting commands. Only local mode has the sample session endpoint and reset controls. In live mode, API Gateway validates JWTs and the handler checks the verified subject against the drive allowlist. The UI accepts a bearer token in memory. A deployed identity provider and token acquisition are external setup steps.

**Intake.** The parser supports one donation with an explicit quantity, size and one named point. The typed Strands tools handle donations, urgency, claims and a read-only summary. Manual and intake confirmation go through the same service. The local demo runs real Strands tool dispatch without a hosted model. With COATBANK_MODEL set to an accessible Bedrock model ID and appropriate region and credentials, a Strands structured output must agree with the explicit draft. Missing or conflicting information asks for clarification. Errors keep local rules available. The model has no write permission. A server tool accepts only the exact confirmed action. The deployment template grants no Bedrock access by default. No live model call was verified.

**Data.** Each table partition key is CoatBank# plus a drive ID. STATE holds a numeric version and compact UTF-8 JSON with bounds, jacket tags, anonymous requests in arrival order, location coordinates, destinations, statuses, hashed actor references for movements, transaction count and timestamps. One bundle is one physical jacket. RECEIPT# plus a SHA-256 hash of the drive, caller and action key holds a compact result, status, intent fingerprint, creation time and expires_at in epoch seconds. TTL cleanup may lag. Replay stops after 24 hours even if the item remains. Tag uniqueness lasts for the life of the drive independently of receipts. Reset replaces a fictional drive's contents.

Flat item estimates include UTF-8 attribute names and values, 32 bytes per field and a 1,024 byte reserve. Either estimate at or above 345,000 bytes is rejected before commit. There is also an input cap of 1,200 jackets and 1,200 slots. These are safety limits, not tested throughput figures. This design suits small student drives. Every mutation contends on one document and rewrites it. A large or busy drive could exceed the Lambda time or memory budget much sooner.

**Concurrency.** TransactGetItems reads the receipt and current drive together. Replaying a matching key returns the original result, even after unrelated writes. Changing the payload on a live key gives 422. The UI reloads the latest state separately. A stale confirmation needs a new preview. A competing claim gives 409. A conditional receipt Put and a version-checked drive Update commit together. A rebuilt transaction has a fresh SDK token. SDK automatic retries are disabled. Six attempts use full jitter capped at 250 ms. The server rereads after ambiguous failures, even without cancellation images. After the sixth failure it reconciles once more and may return 503 with Retry-After. The browser saves the same intent and action key in session storage before sending. Retry on the same tab and drive. Closing the tab loses pending keys.

**Matching.** Source, jacket, eligible request and sink form a capacity-one network. The solver maximizes matches, then counts served at Critical, High and Standard in order. It minimizes summed fit penalty, whole kilometres, then lost old pairs. Stable IDs resolve ties. A preferred size costs 0, an alternate 1 and an explicit fallback 2. Omitted sizes have no edge. Distances are absolute differences along a fictional line in kilometres, not map routes. Minimizing total penalty does not guarantee the greatest number of exact sizes.

The integer weights in coatbank/solver.py start with N=500 and D=100. Each higher weight dominates the maximum sum below it. Bounds grow before a solve. Fresh solves use successive shortest paths and charge one extra unit per new pair. At fixed flow that maximizes retained old pairs. IN_TRANSIT and DELIVERED consume one jacket and one slot each before solving. Only AVAILABLE and PLANNED supply can move. Claim validates eligibility and the committed destination. Delivery preserves it and ends the journey.

One new jacket on unchanged costs uses a static residual graph. An augmenting path can displace existing pairs, including via zero-cost reverse arcs. The shortest hop count at equal cost minimizes disruption for this insertion. Without more flow, only a strictly cheaper replacement is taken. A second distance search can repair potentials. The two-search bound excludes rebuilding, checking, database work and retries. Cache entries are versioned and only published after commit. A cold start installs the saved plan exactly, computes feasible potentials with Bellman–Ford and validates it. Invalid optimality triggers a fresh solve with the event. Changes to urgency, requests, bounds or locks also solve fresh.

For each donation, direct assignment keeps every saved pair, then gives the same jacket to the first eligible waiting slot in arrival order. The preview compares that one event with allowing swaps. No whole-drive gain is inferred.

## Measurements and checks

Windows 11, CPython 3.12.2. The table gives **median / p95 milliseconds** over 40 trials per cell on this machine. Each graph was fully compatible. The clock starts after cloning the input and ends on return from solve, including graph setup, graph cloning or cold installation, feasibility checks, status updates and any static rebuild. Direct comparison times only the scan. These figures exclude browser, network and persistence. Open Transaction evidence for per-request database timing and retry counts.

| Dimensions | Edges | Fresh | Warm | Cold | Direct |
|---|---:|---:|---:|---:|---:|
| 25 × 25 | 625 | 17.5612 / 27.9747 | 1.7470 / 1.9576 | 3.5807 / 6.2097 | 0.0091 / 0.0146 |
| 40 × 40 | 1,600 | 63.5853 / 103.7279 | 4.4610 / 7.1292 | 8.6325 / 14.1779 | 0.0123 / 0.0195 |

See [evidence](evidence/README.md) for commands, environment, failure recovery, screenshots and scope. The independent oracle enumerates every assignment on 1,000 seeded small drives. It compares the objective tuple directly after each event. The lost-response check discards a real success, then repeats the same request. The original receipt comes back and the version changes only once.

## Optional AWS deployment

The local demo already uses an event-listed open-source AWS project. Provisioning cloud resources can cost money. Only run these steps with the account owner's approval.

1. Run package. The launcher builds the React assets, stages pinned CPython 3.12 x86-64 Linux wheels with uv, runs SAM lint and build and restores native libraries omitted by SAM's source copier. Use the resulting .aws-sam/CoatBankBuild/template.yaml. A bare sam build misses this step.
2. Prepare a JWT issuer, audience and authorized subject IDs. Run deploy with a chosen AWS profile and region. Supply Issuer, Audience and DriveAccess as a JSON mapping such as `{"example-subject":["fresh"]}`. Keep the real mapping private. The default grants nobody access. Review changes, permissions, public static site exposure and costs before confirming. The table uses on-demand billing and TTL. The function can get, put and update items in that table. The gateway protects the drive routes.
3. With separate operator permissions, unset COATBANK_LOCAL, set COATBANK_TABLE to the stack's CoatBankTableName output and use `py -3.12 manage.py cloud-seed` or `make cloud-seed`. This only creates missing records. Open the CoatBankUrl output. Sign in using a valid JWT. Test that unauthorized reads fail and a scoped actor can use Fresh drive. Synthetic two-person sessions and resets stay local.
4. For cloud teardown, back up any needed data, then use `sam delete --stack-name CoatBank --region YOUR_REGION` in the same account and review the prompts. This can delete the table. Check the deployment bucket, logs and any separately provisioned identity service for remaining resources. Local teardown never deletes a stack.

## Credits

The volunteer story, objective order, cost equations and test brief were supplied by the project owner. No separate CoatBank_Checks.py was supplied. ChatGPT assisted with planning. OpenAI Codex implemented, tested and documented the project. The jacket SVGs and hanger mark were drawn in code for CoatBank. The local demo uses Microsoft Heera synthetic speech and FFmpeg. No real donations, beneficiary data, testimonials or community impact are claimed.

Dependencies retain their own licenses. React, Vite, Tailwind, FastAPI, Pydantic and Mangum use MIT. TypeScript, boto3, Strands Agents, Playwright and AWS SAM CLI use Apache-2.0. Lucide uses ISC with portions under MIT. Inter uses the SIL Open Font License. DynamoDB Local is downloaded separately under its bundled Amazon license. See the pinned dependency files for versions. The project owner has not selected a license for the original project code.
