# CoatBank operating boundaries

For the [local demo](../README.md#quick-start), the launcher uses a single API process and dummy boto3 credentials. The [Java launcher](../tools/CoatBankLocal.java) sets the Jetty connector host on the pinned JAR before binding. This relies on an internal field. Recheck it and the archive digest before upgrading DynamoDB Local. Both services listen on 127.0.0.1. The route exercise is local-only. Anyone with access can request either fictional demo identity. The hub and carrier controls demonstrate authorization boundaries within that exercise. They do not establish real-world identity. Local users can access the database and both demo identities. Keep real beneficiary and volunteer data out of this environment.

Each partition is keyed by drive. STATE holds a numeric version and compact JSON containing tags, anonymous requests, statuses, actor references, timestamps and counts. RECEIPT items hold the intent fingerprint, result, status and expiry. The size estimate reserves 1,024 bytes per item and 32 per field in addition to encoded names and values. Versioned graph caches are disposable. The client stores pending keys in tab session storage.

## Optional integrations

The [template](../template.yaml) describes an HTTP API with JWT checks on drive routes and a Lambda handler using Mangum. The application checks subject access to the selected drive. A real identity provider and token issuance are external requirements. The UI holds an entered bearer token in memory.

The optional COATBANK_MODEL path needs separate Bedrock permissions. Only structured output that agrees with the explicit local draft is accepted as a model result. Provider failure leaves the local draft available. The model has no mutation tool. The template grants no Bedrock access by default.

## Deployment notes retained for operators

Only local packaging and an offline handler smoke test were verified. The following cloud operations are untested and excluded from the demo.

Provisioning cloud resources can cost money. Only run these steps with the account owner's approval.

1. Run package. The launcher builds the React assets, stages pinned CPython 3.12 x86-64 Linux wheels with uv, runs SAM lint and build and restores native libraries omitted by SAM's source copier. Use the resulting .aws-sam/CoatBankBuild/template.yaml. A bare sam build misses this step.
2. Prepare a JWT issuer, audience and authorized subject IDs. Run deploy with a chosen AWS profile and region. Supply Issuer and Audience. Set DriveAccess to a JSON mapping such as `{"example-subject":["fresh"]}`. Keep the real mapping private. The default grants nobody access. Review changes, permissions, public static site exposure and costs before confirming. The table uses on-demand billing and TTL. The function can get, put and update items in that table. The gateway protects the drive routes.
3. With separate operator permissions, unset COATBANK_LOCAL, set COATBANK_TABLE to the stack's CoatBankTableName output and use `py -3.12 manage.py cloud-seed` or `make cloud-seed`. This only creates missing records. Open the CoatBankUrl output. Sign in using a valid JWT. Test that unauthorized reads fail and a scoped actor can use Fresh drive. Synthetic two-person sessions and resets stay local.
4. For cloud teardown, back up any needed data, then use SAM stack deletion for the actual stack and region in the same account and review the prompts. This can delete the table. Check the deployment bucket, logs and any separately provisioned identity service for remaining resources. Local teardown never deletes a stack.
