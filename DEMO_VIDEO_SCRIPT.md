# CoatBank demo

The local file CoatBank-demo.mp4 runs for **2 minutes 40 seconds**. It uses the built frontend, Chrome, two local volunteer sessions, Strands Agents tool dispatch, Uvicorn and DynamoDB Local. Narration is synthetic. [Measured clip lengths](evidence/recording.txt) place the last spoken word at about 157.61 seconds. The exact narration is in [tests/narration.json](tests/narration.json).

| Seconds | Screen action and spoken point |
|---|---|
| 0–12 | Show the small-only waiting request and L selected. Ask whether to take a large. Identify the fictional drive. |
| 12–45 | Preview the large. Read the arrows from L to B, M to A and S to C. Compare 2/3 directly with 3/3 after two changes. Confirm and distinguish a plan from a delivery. |
| 45–74 | Open Delhi. Make R21 critical. CB-005 moves from R05. Five requests wait, critical coverage rises from zero to one, and transit and delivery remain protected. Confirm. |
| 74–107 | Race two volunteers for one jacket. Point out the alternative. Claim two different jackets. Expand transaction evidence and show the actual retry counts and version checks. |
| 107–126 | Return to Three jackets and reset. Type “Kashmere Gate pe 1 L jacket aaya hai”. Show the Local rules draft. Preview and confirm once. Playwright suppresses the response only after a successful server reply. |
| 126–148 | Show three matches and the saved version. Retry the saved action. Expand evidence for the Strands donation tool and DynamoDB Local receipt read. The transaction count stays fixed. |
| 148–160 | Reload the packing list. Close on three planned and zero delivered. Once published, include the verified repository URL in the YouTube description and closing frame. No public link exists in this local cut. |

## Re-record on Windows

Start CoatBank and make sure FFmpeg, Microsoft Heera and Chrome are available. The commands below overwrite the local MP4 and reset only the three samples in the separate CoatBankBrowser table. Avoid running the browser suite at the same time.

```powershell
.\tests\voice.ps1
.venv\Scripts\python -m tests.record
ffprobe -v error -show_entries stream=codec_name,duration,width,height -of compact CoatBank-demo.mp4
```

For a personal voiceover, keep the timing marks above. Show the real race result even when there are zero retries. The controlled schedule in tests/test_store.py is separate from the video. Never show real tokens, receipts, personal details or raw action keys.

## Before submitting

- Read the [Winter Hacks overview](https://www.wemakedevs.org/aws/winter) and [rules](https://www.wemakedevs.org/aws/winter/rules). Build only from December 17, 2026 at 8 AM IST through the end of December 20 IST. Target **December 20 at 9 PM IST**, three hours before the stated midnight close.
- Confirm every participant is an eligible university student in India aged 18 or older. Each needs a WeMakeDevs account, individual tour registration, event check-in and university verification on AWS Builder Center. Teams have one to four members and each person joins one team.
- General student verification is mandatory and may finish before or after submission. Section 06 separately requires correct registration details and verified student status before the event for Amazon consideration. Check the original account records. Do not backdate anything. No interview or prize is guaranteed.
- Review licenses, AI credits, history and screenshots. With approval, publish the repository, add its actual URL to the video handoff and upload the demo to YouTube as public or unlisted. Verify the repo and video while signed out. Check audio, runtime under three minutes and AWS evidence.
- Submit the public repository URL, YouTube URL and concise writeup once per team. Only submit after approval. Save the actual confirmation.
