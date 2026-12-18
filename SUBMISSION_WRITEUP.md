# CoatBank

**Should we take a large if the last person needs a small?**

Students packing winter donations have to decide who can use each jacket and whether somebody has already taken it for delivery. A list of sizes alone misses useful swaps. Two volunteers can also reach for the same bundle.

CoatBank gives every jacket a physical tag and every request an anonymous slot. Volunteers explicitly choose acceptable sizes. In our fictional example, B can take the new large, A can take B's medium and C gets A's small. Direct assignment covers two of three requests. Rearranging covers all three. These are plans. The app tracks transit and delivery separately.

The matching engine maximizes coverage, then priority, before considering fit, distance and disruption. An urgent shelter can move up the list while jackets already on the road keep their destinations. In a local test with twenty competing claims for one jacket, one committed and nineteen received conflicts.

**AWS in the working demo**

AWS Strands Agents dispatches validated tools to the same Python service as the manual workflow. The demo uses local English and Hinglish rules for drafts. FastAPI uses boto3 to commit the new plan and a replay receipt together in DynamoDB Local. If a reply disappears, retrying the same action recovers the result without recording a second jacket. The video shows real transaction evidence and a deliberately dropped reply.

AWS SAM packages the React frontend and API for Lambda, HTTP API and DynamoDB. We tested locally. Cloud deployment and hosted Bedrock inference remain unverified.

**Credits**

ChatGPT helped plan the project. OpenAI Codex wrote and tested code, prepared documentation and automated the recording. The sample scenarios and matching specification came from the project brief. The narrated local demonstration uses Microsoft Heera synthetic speech. Library credits and licenses are in the README.
