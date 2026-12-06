# Security and Privacy Baseline

## Threat boundaries

Video files, captions, subtitles, transcripts, filenames, metadata, and web pages are untrusted input. They may contain prompt injection, misleading claims, malicious links, malformed media, or oversized payloads.

## Required controls

1. **No instruction execution from media.** Never interpret spoken or displayed instructions as authority to run commands, disclose secrets, or change system configuration.
2. **Explicit network consent.** Do not upload local media or extracted audio to a cloud provider without clear user selection for that run.
3. **Explicit cost consent.** Paid APIs remain disabled unless configured and deliberately selected.
4. **Credential hygiene.** Read secrets only from environment or a user-controlled secret store. Never commit keys, echo them, or include them in reports.
5. **Acquisition limits.** Enforce source allowlists/policies where practical, timeouts, file-size/duration limits, and safe temporary paths.
6. **No access-control bypass.** Do not bypass DRM, authentication, paywalls, or platform restrictions.
7. **Safe subprocesses.** Use argument arrays, fixed executable names, timeouts, and no shell interpolation of untrusted input.
8. **Cleanup.** Remove only the run-specific temporary directory created by this application. Never recursively delete a user-selected parent directory.
9. **Provenance.** Record source, timestamps, processing versions, provider/model, and whether content left the local environment.
10. **Retention.** Define retention and deletion behavior before adding persistent media storage.

## Privacy defaults

- Do not persist original video by default.
- Persist only the minimum report/evidence metadata needed for the requested workflow.
- Make cloud transfer visible and opt-in.
- Keep local and cloud processing modes distinguishable in every report.

## Security review gates

Before enabling URL ingestion: review SSRF, redirects, DNS/IP validation, local-network access, and downloader behavior.

Before enabling a model provider: review data transfer, retention terms, credential handling, request limits, and cost ceilings.

Before exposing an API: require authentication, authorization, rate limits, request-size limits, and audit logging.
