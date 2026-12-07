# Prototype upload protocol: server-side sandbox

No HTTP server, browser connection, file access, external service, or real media. This is an in-process fixture for the existing mobile contract, not production authentication or storage. The UI Site has not changed. The main and worker branches have not changed.

From this directory run `python3 -m unittest -v test_server_sandbox` (standard library only). The original JavaScript simulation is tested separately.

## What this checks

- Status reports exactly which chunks are confirmed after interruption; resend only missing parts.
- An identical retry is a no-op, even when submitted concurrently; a conflict cannot replace the original.
- Parts are checked for position, exact byte length and SHA-256. A complete upload must match the admitted SHA-256 and exact layout before reaching simulated quarantine.
- Synthetic owner scoping, session-scoped token verifier, expiry, and non-disclosing not-found behavior.
- Cancelling or rejecting clears in-memory bytes; stale writes and a completion request cannot resurrect the session. A lock serializes state changes within one process.
- Explicit fixture limits: 20 bytes per upload, chunks up to 4 bytes, 16 sessions, a 120-second lazy expiry. No audio or video is needed to exercise these rules.

## What this does not establish

The caller supplies an already authenticated synthetic owner; this does not implement a real owner session. No durable database, transactions across processes, HTTP streaming limits, aggregate user quotas, retention backend or job state is present. Simulated quarantine is not a storage bucket and not connected to FFmpeg. Use this prototype to derive contract tests, not as the production adapter. Never accept actual phone uploads until the isolation and backend release gates pass.

## Round 006 review notes (2026-12-07)

Internal review of `536e21c282a443a3ac3fa2c1df064cb822629a1a`; no external reviewer result, no runtime changes, and neither of these acceptance checks has been run. The current lock and dictionaries are process-local. Do not infer persistence or multi-process safety from the green fixture tests.

1. **Lost response across a restart.** Return a successful chunk response only after both verified bytes and the corresponding confirmation survive a service restart. A receipt must refer to the exact committed bytes; replaying the same part cannot duplicate them. Define replay for successful completion as well: for the same owner and checksum, an already quarantined upload returns its existing confirmed state and does not create another object; a cancelled upload remains closed.
   - **Synthetic acceptance test:** Against disposable durable storage, stage one known part and drop its response after commit. Restart the service, read status from a separate instance, then retry the same part. Assert a single confirmed part with the exact bytes and correct byte count. Complete, drop that response after commit, restart again, and verify that replay returns the same quarantine result without a duplicate. Repeat with a failure before the chunk commit and assert the part is not confirmed, then can be retried.

2. **Cancellation racing a separate writer/finalizer.** Revocation and the terminal state must be committed before acknowledging cancellation. A late writer or finalizer may finish staging bytes, but must not publish a receipt, quarantine object, or new job after revocation. Keep pending deletion distinct from storage-confirmed deletion; reconcile staged orphans.
   - **Synthetic acceptance test:** On two independent instances sharing disposable storage, pause a part writer just before publishing its receipt, commit cancellation on the second instance, then resume the writer. Repeat with a finalizer paused before quarantine publication, and with quarantine committed before cancellation. Verify that after acknowledged cancellation a fresh instance sees a terminal inaccessible upload, rejects stale writes and finalization, and cannot admit a new job. Verify cleanup independently before reporting physical deletion complete.

Next: implement the smallest durable, synthetic-only adapter that can exercise these checkpoints. Keep the public API, real media and worker integration out of this step.

### Synthetic SQLite follow-through

Implemented `durable_upload.py` as a deliberately tiny adapter reusing the existing fixture rules. One SQLite transaction commits receipts and bytes together; cancellation and finalization share the same transaction lock across connections. After a successful completion the same checksum returns the existing result. A cancelled upload remains closed. The database uses wall-clock expiry across process restarts. Use only a disposable database in a private local directory.

Run `python3 -m unittest -v test_server_sandbox test_durable_upload`. Tests force child process exits before and after commit; the caller checks the reopened database and retries. The cancellation tests coordinate independent connections in both orders, including cancellation while a write is already in its transaction. The synthetic bytes are cleared from logical state only; this does not certify physical erasure from SQLite pages or backups, power-loss recovery, or behavior with separate object storage and a real job queue.

Next: validate the contract through a private local HTTP test harness with synthetic bytes and deliberate response drops. The iPhone Site, `main`, and the media worker are unchanged; no real media or deployment is enabled.

### Loopback HTTP check

`http_fixture.py` opens only a temporary loopback port and uses synthetic bearer identities. It is not a deployed service, a browser login, or a full implementation of the mobile API contract. `synthetic-http-client.mjs` uses the Web Fetch interface; its integration test uses Node, not iPhone Safari. No changes were made to the deployed iPhone demo.

Run `python3 -m unittest -v test_http_fixture` with Node available. The acceptance checks use 6 ASCII bytes, not a film. They prove that a broken mid-chunk request is not counted, a committed chunk remains listed after a lost response and reopening the database, and a client can skip resending it. The client also safely repeats completion when its response is lost. After cancellation the same upload cannot publish a late part or finalize. Access checks cover synthetic identities and grants only.

Before accepting real media: verify the existing demo on Safari on an actual iPhone, then pass the rootless Podman/SELinux worker gates on a suitable host. The fixture is not a substitute for production authentication, durable storage integration, actual worker lifecycle, or retention evidence.

### Private synthetic queue and report contract

The loopback harness optionally wires `SyntheticJobs` to the same SQLite database.
It admits only owned, checksum-verified quarantined fixtures. An owner-scoped
idempotency key returns the original job after a lost response. Status and example
report require the owner; pending, cancelled, expired or source-revoked jobs do
not yield a report. A running synthetic cancel is not complete until the trusted
test driver acknowledges it; the browser has no route to claim or finish jobs.

This last point is a state-machine exercise, not cancellation of a real process.
There is no production job lease/recovery, identity provider, media worker,
deployment, or true report. Source revocation prevents further reads in the
fixture, not physical byte erasure. The Safari demo and its static mock report
have not been connected to this local server. Follow the project acceptance
checklist before using a real file.

Local command: `python3 -m unittest -v test_server_sandbox test_durable_upload test_http_fixture test_synthetic_jobs`.

The Fetch client also submits a verified fixture with a stable idempotency key and
can reopen the same job by ID. The integration test loses the initial job response,
reopens both the SQLite service and the Fetch client, and reads only the marked
example report. It is still a loopback test in Node; Safari and the hosted service
are not connected and no FFmpeg is invoked by this client.
