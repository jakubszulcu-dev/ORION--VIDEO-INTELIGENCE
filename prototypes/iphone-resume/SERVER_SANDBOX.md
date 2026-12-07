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
