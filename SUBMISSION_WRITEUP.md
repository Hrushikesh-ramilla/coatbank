# CoatBank

**CoatBank tells winter drive volunteers which jacket sizes would help now and where a jacket can go if a shelter cancels.**

## Problem

A volunteer receives a large jacket. The only person waiting needs a small. Is it worth accepting the donation? The answer depends on the sizes other people can wear and which jackets have already left the collection point.

## Solution

CoatBank tests each size separately against the saved packing list. In our fictional example, B can wear the large. B’s medium goes to A, freeing A’s small for C. Two changes take the plan from two matches to three.

Volunteers can copy an anonymous donor request or preview a pickup. Once A’s small leaves, only a new small adds a match.

## What makes it interesting

A shelter can cancel while a jacket is on the road. In a separate local exercise, the carrier reviews a new destination along a simulated route. Accepting it changes two other assignments in the same transaction. A declined jacket stays unavailable until the hub acknowledges its return.

## Where AWS fits

AWS Strands Agents dispatches confirmed actions to Python. DynamoDB Local saves a versioned plan and a receipt together. Local rules interpret Hinglish. The demo runs without hosted inference or cloud deployment.

## Technical challenges

The solver prioritizes coverage, urgency, fit, distance and assignment stability. Conditional writes prevent two volunteers claiming the same jacket. A lost reply can be recovered from the receipt without recording another donation.

## Impact

Across 3,375 synthetic drives, CoatBank matched more requests than urgency-first direct assignment in 190 and tied in 3,185. On the final donation alone, eight cases required more than one reassignment to reach the best count. These are simulated matches. No real deliveries are claimed.

## AI tools used

ChatGPT assisted with planning. OpenAI Codex implemented and tested the app, wrote documentation and automated demo capture. The narration uses Kokoro af_heart.

[Project and credits](README.md) · [Candidate walkthrough](docs/demo/candidate.md) · [Verification](docs/verification/README.md)
