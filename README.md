# CoatBank

A packing list for winter donation drives that finds better jacket matches and keeps two volunteers from claiming the same pickup.

[Quick start](#quick-start) · [2:56 demo guide](docs/demo/reviewed.md) · [Architecture](#architecture) · [Tests and timings](#verification-and-benchmarks)

## The problem

The last person waiting needs a small. Someone just donated a large. Should the volunteer take it?

**Yes, if two people who already have a match can change sizes.** B accepts the large, which frees a medium for A. A's small can now go to C.

| Request | Acceptable sizes | Before | Give out only the new jacket | Rearrange the plan |
|---|---|---|---|---|
| A | S or M | S | S | M |
| B | M or L | M | M | L |
| C | S only | Waiting | Waiting | S |
| **Matched** | | **2 of 3** | **2 of 3** | **3 of 3** |

These are fictional requests. All three jackets are still on the packing table.

## Demonstration

**A shelter now needs one of three jackets.** In Fresh drive, the hub previews the cut. SKY-14 keeps its stop. SKY-26 and SKY-38 stay with their volunteer. The solver finds a new stop for SKY-26. Cedar denies a different volunteer at v12, then the carrier accepts at v13. The last jacket stays unavailable until the hub records receipt.

![Two surplus jackets awaiting instructions](docs/images/CoatBank-custody.png)

The carrier and receiving shelter submit separate tag reports. A disagreement blocks delivery until a hub recount and two new reports. The UI labels local role-play. The server enforces drive and action permissions, but anyone on the trusted machine can play any role.

[Reproduce the workflow](docs/demo/reviewed.md) · [Test evidence and scope](docs/verification/reviewed.md) · [Submission writeup](SUBMISSION_WRITEUP.md)

**Which sizes would help?** One small, medium or large would each close the gap. Preview picking up the small for A and only another small helps. Copy a timestamped request for one jacket at the selected collection point. The text contains no request or carrier IDs.

![Helpful sizes before and after protecting the small](docs/images/CoatBank-pickup.png)

![Donation preview showing L to B, M to A and S to C](docs/images/CoatBank-preview.png)

**Three jackets.** The preview compares a direct assignment with two changes to the saved plan. Confirm to save the new destinations.

![Two separate sessions compete for CB-001](docs/images/CoatBank-same.png)

**Two volunteers.** One claim succeeds. The other volunteer sees a different pickup they can choose to claim.

<details>
<summary>Delhi winter drive · What changes when a shelter request becomes critical?</summary>

![Delhi escalation for R21](docs/images/CoatBank-Delhi.png)

CB-005 moves from R05 to R21. Five people still wait. One jacket in transit and one delivered jacket keep their destinations.

</details>

<details>
<summary>Transaction evidence · Two distinct claims and a recovered donation</summary>

![CB-002 succeeds immediately and CB-003 retries once](docs/images/CoatBank-different.png)

In the film CB-002 committed first. The other claim retried once after a stale version. Ordering varies between runs.

![Saved donation result retrieved by TransactGetItems at version 3](docs/images/CoatBank-replay.png)

In a separate drive the browser lost a successful donation reply. The retry read the receipt. The footer stayed at v3 and three transactions. The [recorded run](docs/demo/reviewed-trace.txt) shows v3 on both responses.

</details>

**If a shelter cancels mid-route**, the jacket stays with its carrier. In the separate Reroute exercise, D cancels and the list drops from four active requests to three. Volunteer 2 reviews an alternative stop at Civil Lines. Redirecting the carried large to B lets the hub reassign two jackets and cover all three remaining requests.

![Carrier review of the new stop and two changes at the hub](docs/images/CoatBank-reroute.png)

## How it works

1. Record an anonymous request with a preferred size and any acceptable alternatives. Give each physical jacket a unique tag.
2. Enter a donation manually or check a draft from a message. Preview the changes, then confirm. If the drive changed, review the new preview.
3. Claim a five-minute reservation. Confirm pickup, then record the handover separately as carrier and shelter. A waiting request can become critical without moving jackets that have already left.

**Matched** counts unique assigned requests. **Planned** and **reserved** jackets remain at the hub. **In transit** means picked up for a destination. A jacket awaiting instructions or returning stays with its carrier and covers no request. **Delivered** requires matching reports for the manifest. An **available** jacket has no destination.

### From a question to a safe handoff

- [Size advice](coatbank/planning.py) reads one authorized version, inserts a temporary tag into six independent copies and checks the results. The changes are alternatives. Never sum the gains. A pickup preview repeats the experiment with the jacket and request locked. The copy button checks the saved version again. A real donation still needs a physical tag and confirmation.
- [Rerouting](coatbank/custody.py) runs on Fresh drive, Delhi winter drive and the Reroute preset. The simulated route assumes the carrier is still before the first stop. For each compatible stop along the original segment, the solver fixes the carried jacket there and reallocates the movable stock. The service compares the full objective including that fixed pair. A carrier must accept the exact recomputed assignments on the same drive version. A stale or changed plan requires fresh approval.
- The [intake register](coatbank/inventory.py) checks the exact set of tags and sizes against custody records. It also checks unique destinations, fit and protected pairs. A cancelled or returning jacket stays off the table until carrier acceptance of a new destination or explicit physical receipt at the hub. Only receipt releases it back into stock. Previously saved drives without a register initialize it from existing tags on the next write. These checks cannot verify physical events outside the app.

## Architecture

```mermaid
flowchart TB
  UI[React and TypeScript] -->|Same origin| API[FastAPI on Uvicorn]
  API <-->|Draft| Parser[Local message parser]
  API -->|Donation, escalation, claim| Tools[Strands Agents tools]
  Tools -->|Validated action| Service[Python mutation service]
  API -->|Other writes| Service
  API -->|Preview| Domain[Drive rules and allocation solver]
  Service --> Domain
  Service -->|boto3 transactional reads and writes| DB[(DynamoDB Local)]
  DB --- State[Versioned drive state]
  DB --- Receipts[Action receipts]
```

The [API](coatbank/api.py) serves the compiled frontend and checks drive access. [Drive rules](coatbank/domain.py) apply an action to a copy of the state. The [solver](coatbank/solver.py) returns a plan. The [store](coatbank/store.py) publishes the new graph cache only after a successful commit. The database is authoritative.

## Where AWS fits

- **Strands Agents** provides the typed [tool dispatch](coatbank/intake.py). Confirmed single donations, escalations and claims invoke decorated tools directly. Multi-tag batches use the validated Python mutation path. Local rules extract quantities, sizes and one collection point. A draft cannot write.
- **Cedar** via cedarpy evaluates local saves using server roles and stored ownership, fit and destination. The API validates drive scope and operation confirmation. Domain rules and version conditions remain mandatory.
- **DynamoDB Local** runs the transaction API on the laptop. Keeping the pickup list and receipt in a single transaction lets a volunteer safely recover a missing confirmation. The [capture trace](docs/demo/reviewed-trace.txt) follows CB-003 through both calls.
- **AWS SAM** validates and builds the optional [Lambda package](template.yaml) locally. The demo uses no deployed AWS services or Bedrock inference. See [deployment boundaries](docs/operations.md) for the optional JWT and model configuration.

## Allocation algorithm

The solver fixes reserved, in-transit and delivered pairs and removes them from the optimization first. Every remaining jacket and request has capacity one. A path runs from source to jacket to eligible request to sink. An omitted size has no edge. Each used edge exposes a reverse edge with the opposite cost, including when that cost is zero.

The solver maximizes **matches**, then **Critical, High and Standard counts** in that order, then minimizes **total fit penalty**, **total distance** and **lost existing pairs**, in order. Preferred, alternate and fallback sizes cost 0, 1 and 2. Distance is the difference between two positions on a fictional line in whole kilometres.

In the opening example the augmenting path is **L → B → M → A → S → C**. Traversing B → M and A → S releases the old pairs. The new assignment costs two fit points, but matching C takes priority. The direct comparison keeps every pair and scans waiting requests in arrival order for this donation alone.

**Fresh solve.** Successive shortest paths increase flow until no augmenting path remains. A unit charge on each new pair maximizes retained pairs at fixed flow. Changes to urgency, requests, locks or cost bounds trigger a fresh solve.

**One donation.** With unchanged bounds, the solver clones a versioned residual graph or reconstructs the exact saved plan on a cache miss. It searches from the new jacket. At equal cost, fewer hops break fewer pairs. Without more flow it accepts only a strictly cheaper replacement. A second search may repair potentials. Sorted IDs and heap ordering resolve remaining ties. Invalid residual checks trigger a fresh solve.

<details>
<summary>Integer cost bounds, correctness checks and complexity</summary>

Let N bound the number of pairs and D bound the distance. They start at 500 and 100 and expand before solving. Let q be 1 for a fresh solve and 0 for the reusable graph. For B = N + 1, the implementation uses

```text
distance weight = 1 + q × N
fit weight      = 1 + N × (D × distance weight + q)
urgency unit    = 1 + N × (2 × fit weight + D × distance weight + q)
```

Each unit outweighs every possible lower-order cost combined. The urgency prices in these units are 0 for Critical, B(B − 1) for High and B² − 1 for Standard. At fixed flow these are equivalent to maximizing rewards of B², B and 1. One extra higher-priority match dominates up to N lower-priority substitutions.

For J movable jackets, R open request slots, F units of flow, V vertices and E forward edges including supply and demand, space is O(V + E). Construction scans sorted requests for each jacket, costing O(J log(J + 1) + (J + 1)R log(R + 1) + V + E). A fresh solve adds O((F + 1)(V + E) log V) for heap searches and O(VE) for installing the reusable plan with Bellman–Ford potentials.

A warm insertion clones the graph, sorts the new row and runs at most two heap searches, O(R log(R + 1) + (V + E) log V). A cold insertion also pays for construction and installation. These bounds exclude persistence and retries. Checks cover flow conservation, unique destinations, locked slots, no remaining augmenting path and nonnegative residual reduced costs. The [independent oracle](tests/test_solver.py) checks small examples experimentally. There is no formal verification claim.

</details>

## Concurrency and reliability

**Same jacket.** Two volunteers see CB-001. The first successful claim locks its destination. A second writer reading the new state gets HTTP 409. If both read the old version, the stale write fails its condition and the server rechecks the claim. A suggested alternative still needs a volunteer to claim it.

**Different jackets.** Even unrelated claims share a drive version. A losing writer rereads and retries if its pickup is still valid. The server allows six attempts with jitter, then checks once more for a receipt. A busy drive can return HTTP 503 with `Retry-After`. A stale preview requires a new review.

**Lost reply.** A version tells the browser that something changed. It cannot say which action succeeded. The browser stores ordinary retry keys in tab session storage. Private desk reports stay in memory in the open dialog. Offline editing is disabled.

```mermaid
sequenceDiagram
  participant V as Volunteer
  participant P as Python service
  participant D as DynamoDB Local
  V->>P: Confirm donation with key K
  P->>D: TransactGetItems for state and receipt
  D-->>P: Version 2, no receipt
  P->>D: TransactWriteItems
  Note over P,D: Put receipt if absent or expired<br/>Update drive only if version is 2
  D-->>P: Committed version 3
  P--xV: Reply lost
  V->>P: Retry same donation with K
  P->>D: TransactGetItems
  D-->>P: Saved receipt and current state
  P-->>V: Original result, replay true
```

The receipt key hashes the drive, caller and action key. A separate fingerprint covers the drive, caller and validated intent. A different payload on a live key returns 422. A matching retry returns the original result even after unrelated commits. The UI reloads current state separately. Receipts expire after 24 hours regardless of delayed TTL deletion. Unique physical tags still prevent a second donation under the same tag within the drive.

## Quick start

From the repository root, use Windows PowerShell outside an active virtual environment. Install Python 3.12 with the Windows launcher, uv, Node.js 22.13+ with npm, and a full JDK 17+ with Java on PATH. Use Chrome for browser verification. The [tested versions](docs/verification/README.md) are the reference configuration.

```powershell
py -3.12 manage.py up
```

This command installs the locked Python and npm dependencies, builds the frontend, downloads and checks DynamoDB Local, starts both services and initializes missing drives. Allow internet access for installation. No AWS login, credentials or environment file are needed. Leave optional model settings unset.

Use **Fresh drive** for arbitrary tags and a multi-unit request. Choose **Change need** as the hub. Select the carrier under **Acting as** for pickup or route acceptance. Fresh drive persists across restarts and sample resets.

Open [http://127.0.0.1:8076](http://127.0.0.1:8076). In **Three jackets**, open **Which sizes would help?** and see the moves for L. Close it and preview pickup of CB-001. In **Reroute**, record the cancellation, find a new destination and accept as Volunteer 2. Reset the sample to try **Start return** instead. Try making R21 critical in **Delhi winter drive**. In **Two volunteers**, claim the same jacket, then different jackets. For message intake, reset Three jackets and try *Kashmere Gate pe 1 L jacket aaya hai*. The [demo guide](docs/demo/reviewed.md) includes the controlled failure cases.

| PowerShell | Effect |
|---|---|
| `py -3.12 manage.py seed` | Create missing drives only |
| `py -3.12 manage.py reset` | Replace the four samples, preserving Fresh drive |
| `py -3.12 manage.py teardown` | Stop both local processes and keep the database |
| `py -3.12 manage.py up` | Start again with saved state |

**Troubleshooting.** Check `.local/api.log` and `.local/db.log`. Free ports 8076 and 8765 before starting. Verification also uses 8077. Run teardown from the checkout that started the server. If Java cannot launch the source file, check that a full JDK is active. If the first download fails, check network access and rerun up. Keep the archive checksum check in place.

## Verification and benchmarks

```powershell
py -3.12 manage.py test
py -3.12 manage.py verify
```

The first command runs the Python suite. The second includes it and adds the frontend build, benchmarks, Chrome workflows, SAM lint, Linux packaging and file checks. See the [run record and optional Linux smoke check](docs/verification/README.md).

- **29 tests passed**, with one test-client deprecation warning. The oracle compared objective tuples across 1,000 seeded sequences, including 4,000 warm insertions, 1,000 cold insertions and 1,000 fresh escalations.
- **20 competing claims** on one jacket gave one commit and 19 conflicts. **10 distinct claims** all committed with 28 internal retries in this run. A controlled pair forced one retry. Six forced stale writes returned 503, followed by success and replay with the same key.
- **40 receipt reads** after one donation took 3.981 ms median and 4.554 ms p95 through the local Python store. The version stayed unchanged.
- **Chrome** exercised the sample drives, confirmed recovery after dropping a real reply, and checked a 390 px viewport. There were zero unexpected request, console or page errors.

[Solver timings](tests/bench.py) in **milliseconds, median / p95**, Windows 11, CPython 3.12.2. Each cell uses 40 trials of the same fully compatible input. Start with one fewer jacket than requests and add one L. The timer excludes input copying, browser, network and storage. It includes solver setup, graph cloning or reconstruction, validation and status updates. Direct assignment only scans for a waiting match and cannot rearrange pairs.

| Jackets × requests | Eligible pairs | Fresh | Warm insertion | Cold insertion | Direct |
|---|---:|---:|---:|---:|---:|
| 25 × 25 | 625 | 17.563 / 18.230 | 1.739 / 2.026 | 3.466 / 3.975 | 0.0093 / 0.0171 |
| 40 × 40 | 1,600 | 60.689 / 76.152 | 4.200 / 4.509 | 8.632 / 9.045 | 0.0123 / 0.0285 |

### When do swaps change the count?

Open **Compare results** in Three jackets. With S, M and L arriving in all six orders, CoatBank matched all three every time. Both direct rules matched three only for L, M, S. Each matched two for the other five orders.

| Synthetic comparison | More matched | Tied | Fewer matched |
|---|---:|---:|---:|
| 3,375 drives vs urgency, fit, ID | 190 | 3,185 | 0 |
| Same drives vs urgency, fewest accepted sizes, fit, ID | 162 | 3,213 | 0 |
| Last donation only vs best with all prior pairs fixed | 138 | 3,237 | 0 |
| Last donation only vs best allowing one broken pair | 8 | 3,367 | 0 |
| 100 larger drives vs urgency, fit, ID | 60 | 40 | 0 |
| Same larger drives vs urgency, fewest accepted sizes, fit, ID | 38 | 62 | 0 |

Across 100 larger drives, CoatBank filled 2,352 of 2,500 slots versus 2,245 with urgency-first assignment. That gain of 107 came with 199 old pairs removed during replanning and 40 fewer preferred-size matches. [Reproduce the trade-offs](tests/tradeoffs.py) with `.venv/Scripts/python -m tests.tradeoffs --check`.

Each row counts drives. Rows overlap. The first two policies run from empty. The next two start with the same CoatBank plan after two donations. The larger cases have 25 jackets and 25 requests each. These are synthetic inputs with equal distances. They do not measure real-world impact.

The [study](tests/size_study.py) calls the actual donation service logic and checks all 10,125 small prefixes against enumeration. The app displays [generated results](web/src/study.json). Reproduce them after startup with `.venv/Scripts/python -m tests.size_study --check`. See [method and limitations](docs/verification/README.md#size-study).

## Engineering trade-offs and limitations

- One drive document makes the whole plan easy to validate atomically. Every write rewrites it and competes on one version. The application rejects estimated drive or receipt sizes at 345,000 bytes and caps each collection at 1,200 entries. Dense graphs can exhaust resources well below those limits.
- Stability applies to the current update. Several donations can move a jacket repeatedly. Minimizing total fit penalty can also trade one exact fit for several acceptable alternatives.
- Retries are bounded. Recover pending actions in the same tab and drive. Closing the tab can lose the key. A sample reset replaces its contents and advances the version without purging old receipts.
- Local sessions are for a trusted machine. Use fictional data only. The parser handles a narrow message format. The samples provide no evidence of field adoption, actual travel times or real deliveries.

## AI tools and attribution

The organizer's [Winter Hacks ideas](https://www.wemakedevs.org/aws/winter) include the related **Blanket Run** prompt. All architecture, solver rules, scenarios, objective order, cost equations, competitive research and outputs were architected and designed by myself. OpenAI Codex was used to write boilerplate, test-case scaffolding and automated demo capture. The reviewed film and fallback use FFmpeg and the local Kokoro-82M voice af_heart. The jacket SVGs and hanger mark were drawn in code for CoatBank.

React, Vite, Tailwind, FastAPI, Pydantic and Mangum use MIT. TypeScript, boto3, Strands Agents, [cedarpy](https://github.com/k9securityio/cedar-py), Playwright and AWS SAM CLI use Apache-2.0. Lucide uses ISC with portions under MIT. Inter uses the SIL Open Font License. [DynamoDB Local](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/DynamoDBLocal.DownloadingAndRunning.html) downloads separately under its bundled Amazon license. See the [frontend](web/package-lock.json), [local Python](requirements.lock) and [Lambda](lambda.lock) locks. No license has been selected for the original project code.
