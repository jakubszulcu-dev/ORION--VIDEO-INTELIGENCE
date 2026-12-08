# Security and Privacy Baseline

## Threat boundaries

Video files, captions, subtitles, transcripts, filenames, metadata, and web pages are untrusted input. They may contain prompt injection, misleading claims, malicious links, malformed media, or oversized payloads.

## Required controls

1. **No instruction execution from media.** Never interpret spoken or displayed instructions as authority to run commands, disclose secrets, or change system configuration.
2. **Explicit network consent.** Do not upload local media or extracted audio to a cloud provider without clear user selection for that run.
3. **Explicit cost consent.** Paid APIs remain disabled unless configured and deliberately selected.
4. **Credential hygiene.** Read secrets only from environment or a user-controlled secret store. Never commit keys, echo them, or include them in reports.
5. **Acquisition limits.** Before URL acquisition, enforce source policies, timeouts, file-size/duration limits, and safe temporary paths.
6. **No access-control bypass.** Do not bypass DRM, authentication, paywalls, or platform restrictions.
7. **Safe subprocesses.** Use argument arrays, fixed executable names, timeouts, and no shell interpolation of untrusted input.
8. **Cleanup.** Remove only the run-specific temporary directory created by this application. Never recursively delete a user-selected parent directory.
9. **Provenance.** Record source, timestamps, processing versions, provider/model, and whether content left the local environment.
10. **Retention.** Define retention and deletion behavior before adding persistent media storage.

## Current local MVP controls

- Only local filesystem paths are accepted; URL downloading and outbound media requests are not implemented.
- FFprobe and FFmpeg are launched with argument arrays and `shell=False`.
- FFprobe and FFmpeg input protocols are restricted to `file`, preventing local playlists/manifests from initiating HTTP/HTTPS/other network fetches through FFmpeg. Metadata output is limited with `-show_entries`.
- FFprobe and FFmpeg operations share one total probe-plus-extraction timeout; frame extraction runs as one bounded FFmpeg process. FFprobe stdout is capped at 4 MiB and stderr at 1 MiB; FFmpeg stderr is capped at 8 MiB.
- Failed extraction removes only its newly created run directory.
- Frame extraction rejects intervals outside valid numeric bounds, caps output at 1,000 frames, and rejects media longer than six hours.
- Frame outputs are written under a newly created per-run directory and FFmpeg's no-overwrite option is enabled.
- Frame timestamps are read from FFmpeg `showinfo` metadata rather than guessed from requested intervals.
- Local caption files larger than 20 MiB are rejected.
- CI tests include a synthetic media integration case; CI installs FFmpeg/FFprobe explicitly.
- No model calls, transcription, URL downloads, cloud uploads, or paid provider calls exist in the current MVP.

## Residual risks

- FFmpeg is a complex parser for untrusted media. Protocol restrictions prevent network protocols but do not sandbox filesystem access or native parser vulnerabilities. The current CLI does not sandbox FFmpeg at the OS/container level. For hostile media, use a dedicated isolated process/container with CPU, memory, filesystem, and network restrictions.
- The test corpus is synthetic and small. Real-world codec, variable-frame-rate, malformed-container, and unusual-stream testing remains necessary.
- Input files are capped at 2 GiB, every reported video stream is capped at 33,177,600 pixels per frame, FFprobe output is capped, and extracted-frame output is capped at 512 MiB. A large or adversarial local media file can still consume substantial CPU and filesystem resources; OS/container isolation is not yet implemented.
- The current CLI is not a network service and has no authentication/API surface. Reassess authentication, authorization, rate limits, and SSRF before adding a service or URL ingestion.

## Privacy defaults

- Do not persist original video by default.
- Persist only the minimum report/evidence metadata needed for the requested workflow.
- Make cloud transfer visible and opt-in.
- Keep local and cloud processing modes distinguishable in every report.

## Security review gates

Before enabling URL ingestion: review SSRF, redirects, DNS/IP validation, local-network access, and downloader behavior.

Before enabling a model provider: review data transfer, retention terms, credential handling, request limits, and cost ceilings.

Before exposing an API: require authentication, authorization, rate limits, request-size limits, and audit logging.


## Phase 2 URL intake policy (pre-download gate)

- The initial source URL must use HTTPS, have no embedded credentials, use the default HTTPS port, and match the exact supported-host allowlist in `orion_video.source_policy`.
- IP-literal hosts, unsupported hosts, URL fragments, malformed URLs, oversized URLs, and control/whitespace characters are rejected.
- DNS is resolved before acceptance; every returned A/AAAA address must be globally routable. A mixed public/private DNS answer is rejected.
- DNS failures and empty DNS answers fail closed.
- The current system resolver call has no application-enforced hard timeout; platform DNS resolution may block. This preflight must not be used as a network enforcement boundary.
- FFmpeg's `protocol_whitelist` is set to `file` for local inputs; this is a protocol-level defense, not a filesystem sandbox.
- The URL validator is deliberately **not** described as complete SSRF protection. It validates only the user-supplied entry URL. It does not control redirects, extractor-generated requests, manifest URLs, CDN hosts, or media segment requests.
- Do not connect this validator to a downloader until the complete outbound network path enforces destination policy at connection time, including redirects and every subsequent request. DNS validation followed by a separate hostname resolution is vulnerable to rebinding/TOCTOU.
- yt-dlp remains optional and is not yet invoked by the application. No URL download is currently possible through the ORION CLI.


## Required downloader egress boundary (not implemented)

- A downloader-level `--proxy` setting is not sufficient. yt-dlp supports per-request proxy overrides and no-proxy exclusions; the worker must be unable to open direct outbound sockets.
- Run acquisition in an isolated worker/container/network namespace whose only outbound destination is the egress gateway. Deny direct TCP/UDP/DNS egress from the worker.
- The gateway must allow only HTTPS CONNECT to port 443 for extractor-approved hostnames, resolve A/AAAA answers itself, reject every non-global address, and connect to the vetted numeric IP without a second DNS lookup.
- Re-check every new destination for redirects, extractor requests, manifests, CDN endpoints, and media segments. Unknown hosts fail closed.
- Do not provide cookies, account credentials, user configuration, plugin directories, remote components, or file-URL access to the downloader.
- Add integration tests for direct-egress denial, proxy bypass attempts, private/link-local/reserved IPv4 and IPv6 destinations, redirect-to-private targets, manifest/segment targets, and DNS-rebinding resistance.
- This is a design requirement only. No downloader or network acquisition is enabled in the current CLI.


## Resource ceilings added

- Local input files larger than 2 GiB are rejected before FFprobe starts.
- Video streams with invalid/non-positive dimensions or more than 33,177,600 decoded pixels per frame are rejected.
- These checks reduce accidental and adversarial resource use but do not replace OS-level CPU, memory, filesystem, and process isolation.
- Aggregate extracted-frame output is capped at 512 MiB; FFmpeg stderr at 8 MiB; FFprobe stdout at 4 MiB and stderr at 1 MiB. These application-level ceilings do not replace OS/container isolation.
- The pixel ceiling is checked against every video stream reported by FFprobe, not only the first stream selected for metadata display.
- FFprobe JSON output structure is validated before stream and format fields are accessed; malformed metadata fails with a typed MediaToolError.


## Local media worker sandbox — required, not yet implemented

See `docs/MEDIA_SANDBOX.md` for the implementation and verification contract. The current CLI still runs FFmpeg/FFprobe directly on the host. Protocol restriction to `file` blocks network protocols but does not prevent local filesystem reads or native parser exploitation.

The future local worker must have no network, a read-only root, a non-root identity, no capabilities, no-new-privileges, seccomp/MAC enforcement, explicit CPU/memory/PID/file/tmp limits, and only the exact input (read-only) plus per-run output (read-write) mounts. It must use an immutable image digest and fail closed if the runtime or any required control is unavailable. No host execution fallback is permitted. Container isolation is defense in depth, not a VM; kernel/runtime vulnerabilities remain residual risks.
