# CoatBank

**A winter drive packing list that finds a jacket for more people and keeps two volunteers from claiming the same pickup.**

## Problem

A student volunteer has a large jacket in hand. The only person still waiting needs a small. Meanwhile, two volunteers are getting ready to deliver the same bundle. A list of sizes and names cannot tell them which plans can safely change.

## Solution

CoatBank gives each jacket a physical tag and each request an anonymous ID. Volunteers record which sizes are acceptable. They preview a donation, see who would move and confirm the change. A shelter can raise an urgent request without redirecting jackets already in transit or delivered.

## What makes it interesting

In our fictional example, B accepts the new large. That frees a medium for A and a small for C. Direct assignment leaves C waiting. Rearranging two plans covers all three requests.

The matching algorithm first fills as many requests as possible. It then considers urgency, fit and travel distance, and changes as few existing assignments as possible.

## Where AWS fits

AWS Strands Agents dispatches the confirmed donation to the same Python service as the manual form. Local rules interpret the Hinglish message. The demo runs on a laptop with DynamoDB Local and uses no hosted model or cloud deployment.

## Technical challenges

Competing volunteers can read the same packing list. A conditional write checks its version. A second volunteer can retry a different pickup, while an already claimed jacket produces a conflict.

A reply can also disappear after a successful save. One DynamoDB transaction writes the plan and a receipt together. Retrying the same action recovers that receipt without adding another jacket.

## Impact

In the Delhi sample, raising one request to critical serves it while keeping 20 of 25 requests matched. These are simulated plans. No real deliveries are claimed.

## AI tools used

ChatGPT assisted with planning. OpenAI Codex implemented, tested and documented CoatBank and automated the demo capture. The final narration uses the local Kokoro synthetic voice af_heart.

[Project and credits](README.md) · [Demo walkthrough](docs/demo/README.md) · [Verification](docs/verification/README.md)
