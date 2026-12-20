# CoatBank

A volunteer has one small jacket left. The person waiting needs a small, but someone just donated a large. Can the large help?

CoatBank tests each size against the current packing list. In our example, B can take the large. B’s medium goes to A, freeing A’s small for C. All three now have a match. If A had already left with the small, only another small could close the gap. Volunteers can copy an anonymous donor request in English or Hindi.

When a shelter cuts its request from three jackets to one after pickup, the other two stay with the carrier. CoatBank finds a compatible stop for one. Only its carrier can accept the change. The other jacket stays unavailable until the hub confirms receipt. Delivery requires the carrier and receiving shelter to independently report the same tags.

## Engineering

The allocation algorithm prioritizes coverage, urgency, fit, distance and stability. In 100 synthetic drives of 25 jackets and 25 requests, CoatBank beat an urgency-first, fit-based direct method in 60 and tied in 40. It matched 107 more requests overall while removing 199 earlier jacket assignments across all arrivals. These are simulated matches, with no real deliveries claimed.

AWS Strands Agents tools dispatch confirmed donations, urgency updates and reservations directly to Python. Cedar checks permissions. DynamoDB Local conditionally saves the packing list and receipt in one transaction. Retrying a dropped reply recovers the original result without adding a second jacket. English and Hinglish message drafts use local rules. The demo uses local role-play, simulated routes and no cloud deployment or hosted model.

## AI tools

OpenAI Codex was used to write boilerplate, test-case scaffolding and automated demo capture. All architecture, solver rules and outputs were architected and designed by myself. Narration uses the local Kokoro af_heart voice.

[How to run](README.md#quick-start) · [Verification](docs/verification/reviewed.md) · [Film guide](docs/demo/reviewed.md)
