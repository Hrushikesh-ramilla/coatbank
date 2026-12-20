# CoatBank | Candidate demo

**2:56 · English · 1280 × 720** · [Recording details](../verification/candidate.txt) · [Execution trace](candidate-trace.txt) · [Fallback video guide](README.md)

Start with the [local app](../../README.md#quick-start). The sample resets used for recording ran in a dedicated DynamoDB Local table. Reset each exercise before following it on a used database. Absolute versions and timing can differ.

| Time | What to try | Visible evidence |
|---|---|---|
| 0:00 | In Three jackets, inspect the waiting row and open Which sizes would help? | C accepts S only. S, M and L each add one match on their own. |
| 0:13 | See moves for L, then preview L donation | L → B, M → A, S → C. Two prior pairs change. |
| 0:28 | Cancel, reopen advice and copy the request | A public collection point, alternative sizes, timestamp and no recipient details |
| 0:34 | Preview pickup for CB-001 | Only S helps once that jacket leaves. Close without claiming. |
| 0:42 | Make R21 critical in Delhi | R05 waits instead, two existing destinations stay locked. |
| 0:50 | In Reroute, record cancellation from D | Three of four matched becomes two of three active. The carried L is unavailable. |
| 1:03 | Find a new destination | Civil Lines lies on the simulated route. Two hub swaps would cover all three active requests. |
| 1:11 | Accept as Volunteer 2 | One transaction fixes L to B and changes the hub assignments. Two at the hub, one carried. |
| 1:17 | In a separate reset run, cancel and start return instead | Physical receipt is required at the hub. The browser test also confirms the receipt. |
| 1:22 | Claim the same jacket in Two volunteers | One winner and one HTTP 409, with a suggested alternative |
| 1:29 | Claim different jackets and expand Transaction evidence | Both succeed. One retries after a real stale version. |
| 1:42 | Reset Three jackets and enter “Kashmere Gate pe 1 L jacket aaya hai” | Rules extract a single L at Kashmere Gate. |
| 1:49 | Preview, confirm and retry after a suppressed response | Version 3 and three transactions before and after replay |
| 2:03 | Open Compare results, then Synthetic drives | Six orders, 3,375 exhaustive small drives and 100 seeded larger cases. [Method](../verification/README.md#size-study) |
| 2:24 | Follow the previously recorded donation through the trace | Strands Agents, Python, DynamoDB Local and the original receipt |
| 2:46 | Reload the packing list | Three planned, zero delivered |

## How the recording was made

Playwright drove the real UI and captured its rendered animation frames. The edit uses close-ups and highlights, with Kokoro af_heart narration and FFmpeg. During the independent race a barrier synchronized two initial reads. The second writer resumed after the first committed. Scheduling determined the conflict, and DynamoDB Local enforced the condition. The displayed results came from the real requests.

For recovery the browser let the server finish, checked success, then suppressed the response. Retrying reused the saved key. Capture-only observers logged the Strands tool stream, Python mutation, transactional reads and successful boto3 transaction. The terminal view formats those events without actor IDs, keys or receipt bodies. No live Bedrock invocation or cloud deployment is shown.

## Narration

**00:00.30 – 00:05.89** — The last person needs a small jacket. Someone just donated a large. Can we still help them?

**00:06.80 – 00:12.39** — CoatBank tries each size separately. A small, medium or large would each help one more person.

**00:13.70 – 00:19.80** — Here's why. Only B accepts the large. B's medium goes to A. That frees the small for C.

**00:21.40 – 00:27.07** — Both jackets have to move. A direct handout leaves C waiting. This plan covers all three.

**00:28.20 – 00:32.40** — Before saving, I can copy a donor request without sharing anyone's name.

**00:34.00 – 00:40.02** — What if the small leaves for A? Now only a small helps. Closing this preview keeps our original plan.

**00:41.80 – 00:48.69** — In Delhi, an urgent request redirects one jacket. Five people still wait. Two destinations stay protected.

**00:50.00 – 00:55.12** — Now a shelter cancels. Volunteer two is already carrying a large jacket to D.

**00:56.20 – 01:02.11** — We close that request. Two of the three remaining people have matches. The jacket stays with its carrier.

**01:03.70 – 01:10.08** — CoatBank checks stops along the sample route. A stop at Civil Lines lets us make those same two swaps.

**01:11.50 – 01:16.56** — The carrier accepts. Three tags accounted for. Two jackets at the hub, one on the road.

**01:17.20 – 01:21.25** — If the carrier declines, only the hub can confirm a physical return.

**01:22.00 – 01:28.02** — What if two volunteers claim the same jacket? Only one succeeds. The other gets a different suggestion.

**01:29.50 – 01:35.75** — On different jackets, both succeed. We synchronized the first reads so you can see a real version conflict.

**01:36.70 – 01:40.63** — The second claim checks the updated list and succeeds on one retry.

**01:42.00 – 01:47.44** — A volunteer types in Hinglish. Local rules find one large jacket at Kashmere Gate.

**01:49.00 – 01:54.33** — I confirm it. Our browser test drops the reply after the database saves the donation.

**01:55.60 – 02:02.51** — I retry the saved action. The version and transaction count stay exactly the same. No duplicate jacket.

**02:03.50 – 02:10.05** — We tried all six arrival orders. Direct assignment covers everyone once. CoatBank does it every time.

**02:11.00 – 02:18.19** — Across three thousand three hundred and seventy-five synthetic drives, we beat direct assignment a hundred and ninety times.

**02:18.90 – 02:22.95** — On the last donation, allowing one change still fell short eight times.

**02:24.00 – 02:31.13** — Here's the donation we retried. The Strands Agents tool calls our Python service. It checks for an existing receipt.

**02:32.10 – 02:36.90** — DynamoDB Local checks the version and saves the receipt and packing list together.

**02:38.50 – 02:45.52** — On retry, it finds that receipt and returns the original result. Everything ran locally, without a hosted model.

**02:46.60 – 02:54.02** — Back at the collection point, three jackets are planned. None has been delivered yet. Each volunteer knows which jacket to pick up.
