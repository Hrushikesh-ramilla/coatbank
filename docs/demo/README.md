# CoatBank demo guide · approved fallback

The [updated candidate](candidate.md) includes additional workflows. This page describes the preserved earlier recording.

The approved recording is **2:48** at 1280 × 720. The [timed transcript](narration.md) follows the final soundtrack. The [edit notes](changes.md) explain how the close-ups were made. All four drives use fictional records.

| Time | What to look for | How to check it |
|---|---|---|
| 0:00 | A waiting small and a new large | Open Three jackets, reset the sample and keep L selected. |
| 0:06 | L to B, M to A, S to C | Preview, compare with direct assignment, confirm and reload. |
| 0:31 | Delhi has 20 matches and 5 waiting | Open Delhi winter drive and reset. One in-transit and one delivered jacket already count towards the 20. |
| 0:45 | Urgency changes the destination of CB-005 | Make R21 critical. R05 now waits. Confirm to save the change. |
| 1:01 | Two volunteers race for CB-001 | Reset Two volunteers and claim the same jacket. The second claim gets HTTP 409. |
| 1:15 | Two independent claims succeed | Claim different jackets, then expand Transaction evidence. |
| 1:34 | A local draft | Reset Three jackets. Open English / Hinglish intake, enter “Kashmere Gate pe 1 L jacket aaya hai” and select Read message. |
| 1:53 | The browser loses the server's reply | The [browser test](../../tests/browser.py) discards a real success. It also reloads before retrying. |
| 2:07 | The same action recovers its original result | Compare the footer before and after retry. The recording stays at version 4 and four transactions. |
| 2:20 | Backend evidence | Compare the [redacted execution trace](donation-trace.txt) with [Strands dispatch](../../coatbank/intake.py) and [the transaction](../../coatbank/store.py). |
| 2:38 | The final list | Three jackets have a planned destination. None is marked delivered. |

## What the controls did

The screen capture used the real local server, a dedicated DynamoDB Local table and two separately issued volunteer sessions. During the different-jacket race, a barrier held both initial reads at the same version. It released the second writer after the first committed. The failed condition, refresh and successful retry came from the application. The [synchronized test](../../tests/test_store.py) exercises the same ordering. A normal click may produce zero retries.

For the donation, capture-only observers logged the Strands stream, Python mutation, successful boto3 transaction response and receipt lookup. The terminal panel formats those observations. It omits actor references, keys, fingerprints and receipt bodies. The browser suppressed the reply after a successful write. The second request used the original action key. The trace is specific to this recording. Versions increase on sample reset, so another run can show different numbers.

The recording used Strands Agents 1.12.0. The submission updates dependency pins and restricts local networking. The demo flow was checked again on the updated build. No Bedrock inference or AWS cloud deployment appears in the video.

The original Windows capture utilities [record.py](../../tests/record.py), [voice.ps1](../../tests/voice.ps1) and [narration.json](../../tests/narration.json) are preserved for the earlier 160-second cut. They do not reproduce the final edit. Both video files stay outside Git.
