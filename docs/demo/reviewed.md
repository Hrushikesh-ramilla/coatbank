# CoatBank reviewed demo

The recommended local file is `submission/CoatBank-reviewed.mp4` (176.000 seconds, 1280 × 720, 24 fps). The video is deliberately excluded from Git. The [narration timeline](reviewed-lines.json) lists start seconds, spoken text and local clip ID. [Recorded Python output](reviewed-trace.txt) comes from observers on the confirmed donation, database calls and receipt lookup.

## Follow the film

| Time | What to try |
|---|---|
| 0:00 | In Three jackets, choose Which sizes would help, then See moves for L and Preview L donation. B can use L, A takes M, C receives a planned S. |
| 0:28 | Cancel the preview. Copy the anonymous request, try हिंदी, then preview picking up CB-001. Only S still adds a match. |
| 0:41 | In Delhi winter drive, make R21 critical. R05 waits, two locked destinations stay put and five requests remain open. |
| 0:50 | In Fresh drive, change a three-jacket request to one. Follow the steps below. |
| 1:22 | In Two volunteers, claim the same jacket, then different jackets. A claim reserves stock at the hub. In the recording, a test barrier aligned the two reads for a real conditional conflict. |
| 1:42 | Reset Three jackets and enter “Kashmere Gate pe 1 L jacket aaya hai”. Read the draft, preview and confirm. The browser test discards the first successful reply. Retrying the original key leaves v3 and three transactions unchanged. |
| 2:03 | Compare results covers six orders, 3,375 small drives and 100 larger synthetic drives. Wins are counted per drive. The bottom note counts extra matches and cumulative changes separately. |
| 2:24 | The recorded trace shows direct Strands tool execution, Python, transactional reads, conditional receipt insertion and an update guarded by the expected version. The retry reads the original receipt. |
| 2:46 | The three-jacket sample closes with three planned and zero delivered. |

## Recreate the Fresh drive scene

Use fictional data on a trusted loopback machine. The automatic walkthrough uses a new disposable table every time, leaving the user's Fresh drive alone.

1. On an empty Fresh drive add request NORTH, quantity 3, preferred L, Nizamuddin Shelter. Add L jackets SKY-14, SKY-26 and SKY-38 at Kashmere Gate. Set the collection point explicitly.
2. As Volunteer 1, claim each jacket, open Pickup and confirm physical pickup. Add EAST for one L at Civil Lines. Three of four requests have matches.
3. Select Change need on a NORTH row, act as Hub, set New count to 1, preview and confirm. SKY-14 stays assigned. The other two remain with Volunteer 1.
4. Review SKY-26 as Volunteer 1. Find a new destination. Trying to accept as Volunteer 2 returns 403. The drive stays at v12 in the recorded run. Volunteer 1 can accept the same valid proposal at v13.
5. Choose SKY-38. No further match is available. Start the return as Volunteer 1. Only the Hub session can confirm receipt. Do this only after the physical return.
6. For SKY-26, separately submit SKY-26 as Volunteer 1 and as Shelter · Civil Lines. Neither answer is shown to the other before both submit. A mismatched tag opens a discrepancy. The hub can start a recount. Each side then reports again.
7. For a separate batch example, enter “Kashmere Gate. 2 M aur 1 L.” Enter three unique physical tags, preview and confirm. The local parser never writes.

The recorded version numbers depend on using an empty table and the exact action order. Resetting a sample increases its version. For the older chain, select Reroute, record the cancellation from D, find a new destination and accept as Volunteer 2. The same solver can reassign two hub jackets while the carrier changes stop.

## Capture and review

Run from the project root after [startup](../../README.md#quick-start). These commands use separate disposable local tables and write captures under the ignored `.local/review` folder. Close other tests on ports 8077 and 8078 first.

```powershell
.venv/Scripts/python -m tests.custody_browser
.venv/Scripts/python -m tools.film
```

The film uses browser captures, samples of the actual swap animation and a typeset execution trace. The shared-read barrier and dropped browser response are deliberate test conditions. The data and transaction responses are genuine local results. The first volunteer to reserve the same jacket can vary. Inspect captures before reusing any highlight coordinates. The video was recorded before adding the explicit save confirmation header. Both browser suites passed again with the header enforced.

The Windows editing workspace retains the raw captures, WAV clips, renderer and QA scripts under `.local/review`. The previous final's source snapshot is in `.local/review/final-snapshot`. Source media, voice model and generated video files are excluded from the public checkout. The older [candidate walkthrough](candidate.md) describes an earlier revision.
