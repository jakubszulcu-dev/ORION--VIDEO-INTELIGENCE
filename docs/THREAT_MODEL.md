# Threat Model — ORION Video Intelligence

**Status:** Initial working model, 2026-12-06. This is not a completed independent security audit.

## Scope

This model covers the current local-only CLI and the planned public-video acquisition path. It does not authorize network downloading, cloud uploads, account login, or model-provider calls. The default execution path remains local and offline.

## Assets to protect

- User-selected local video, audio, caption, and subtitle files.
- User filesystem contents outside the application's run-specific output directory.
- Extracted frames, parsed captions, metadata, evidence records, and reports.
- Source URL and source provenance.
- Future provider credentials and user consent settings (not currently implemented).
- Integrity of the application, its dependencies, and its CI/release artifacts.

## Actors and trust assumptions

| Actor / component | Trust level | Relevant concern |
|---|---|---|
| User | Authorized operator | Selects inputs and output destinations |
| Video/caption/metadata input | Untrusted | May be malformed, oversized, or contain prompt injection |
| Remote source website | Untrusted | May redirect, return malicious manifests, or change DNS |
| Extractor/downloader code | Trusted code, untrusted inputs | May issue many requests and honor per-request proxy settings |
| FFmpeg/FFprobe | Complex native parser | May contain vulnerabilities when processing hostile media |
| Local OS and container runtime | Security boundary | Must enforce filesystem and network isolation |
| Future egress gateway | Security-critical component | Must validate and pin every outbound destination |
| Future AI provider | External processor | Data transfer, retention, cost, and prompt-injection concerns |

## Trust boundaries and data flow

1. **CLI to local filesystem:** local paths are user input. Resolve and validate paths; write only to newly created run-specific directories; never delete a user-selected parent directory.
2. **Local media to FFmpeg/FFprobe:** media bytes and metadata are untrusted. Use argument arrays, fixed executables, timeouts, bounded output, and eventually OS/container resource isolation.
3. **URL intake to network acquisition:** the current URL validator is only a preflight gate. It does not authorize a network request.
4. **Future downloader worker to egress gateway:** the worker must have no direct outbound route. The gateway is the only permitted egress path and independently checks each destination.
5. **Analysis to external model/provider:** not implemented. Future cloud transfer must be explicit, per-run, cost-bounded, and accompanied by retention disclosure.

## Threat scenarios and controls

| Threat | Current control / status | Required verification |
|---|---|---|
| Unsupported scheme, credentials, non-default port, IP literal, malformed or oversized source URL | Implemented in `source_policy.py`; covered by tests | Keep parser and normalization tests |
| DNS resolves to loopback, private, link-local, reserved, or mixed public/private addresses | Entry-URL preflight rejects non-global answers | Add IPv4/IPv6 boundary tests; do not treat preflight as connection enforcement |
| DNS rebinding between validation and connect | Not mitigated by entry-URL preflight | Gateway must resolve once, validate all answers, and connect to the exact vetted numeric IP |
| Redirect, extractor, manifest, CDN, or media-segment SSRF | Network downloader disabled | Gateway must validate every new destination; add redirect and manifest fixtures |
| Downloader bypasses configured proxy | yt-dlp tests show per-request proxy overrides and no-proxy exclusions are supported; a configured proxy alone is insufficient | Worker network policy must deny direct egress; test proxy-bypass attempts |
| Malicious or malformed media exploits FFmpeg | Subprocess arguments, timeout, duration/frame limits; OS sandbox not implemented | Run hostile-media tests in a container with CPU, memory, filesystem, process, and network limits |
| Resource exhaustion via huge files, metadata, high-resolution frames, captions, or many frames | Caption 20 MiB cap; input-file 2 GiB cap; 33,177,600-pixel ceiling across every video stream; frame count and duration caps; FFprobe stdout 4 MiB/stderr 1 MiB, FFmpeg stderr 8 MiB, extracted-frame output 512 MiB; subprocess timeouts | Add OS/container CPU, memory, process and filesystem limits; expand malformed-media corpus |
| Prompt injection in captions, transcript, or frames | Content is defined as untrusted; no model integration exists | Preserve provenance; model instructions must treat media content as data, never authority |
| Hidden upload or unexpected API cost | No cloud/model calls or paid services implemented | Explicit per-run consent, provider disclosure, cost ceilings, and auditable transfer logs |
| Secrets/configuration inherited by downloader | No downloader exists | Use a clean environment; no browser cookies, credentials, user config, plugin directories, or remote components |

## Downloader release gates

Do not enable the downloader until all of these are true:

- The downloader runs in an isolated worker/container with no direct internet route.
- The worker can reach only the dedicated egress gateway; direct TCP, UDP, and DNS are denied at the network layer.
- The gateway accepts only the required HTTPS tunnel protocol and port, applies a narrow extractor-specific hostname policy, resolves A/AAAA, rejects all non-global destinations, and pins the actual socket connection to a vetted IP.
- Redirects, extractor requests, manifests, CDN endpoints, and media segments all pass through the gateway.
- Integration tests prove private IPv4/IPv6 destinations, redirect-to-private targets, DNS rebinding, unknown hosts, and proxy-bypass attempts fail closed.
- Download size, duration, playlist count, concurrency, and wall-clock time have hard limits.
- Cookies, login, account credentials, user config, plugins, remote components, DRM/paywall bypass, and file URLs remain disabled.
- A separate security review approves the implementation and the relevant CI suite is green.

## Residual risks

- The platform DNS resolver used by the current preflight function has no application-enforced hard timeout and may block.
- FFmpeg/FFprobe are restricted to the local `file` input protocol, which blocks network protocols but still permits local file references from some playlist/container formats. Their filesystem access and native parser attack surface are not isolated at the OS/container level.
- The synthetic media test corpus is small and does not establish safety against all malformed or adversarial media. FFmpeg/FFprobe are not yet isolated at the OS/container level.
- The planned egress gateway and worker isolation are design requirements only; neither exists yet.


## Resource-ceiling update — 2026-12-06

- The local media preflight now rejects source files larger than 2 GiB before invoking FFprobe.
- It rejects invalid/non-positive video dimensions and streams exceeding 33,177,600 pixels per frame.
- These are application-level admission checks, not a sandbox. Current additional ceilings are 512 MiB aggregate frame output, 8 MiB FFmpeg stderr, 4 MiB FFprobe stdout, and 1 MiB FFprobe stderr. They do not replace OS/container CPU, memory, process, and filesystem isolation.
- Follow-up review confirmed that FFmpeg may select a video stream other than the first stream. The pixel ceiling is therefore enforced against every reported video stream; a missing/invalid dimension fails closed.


## Local media worker gate — design only

ADR-009 and `docs/MEDIA_SANDBOX.md` define the required local parsing boundary. The current CLI still executes FFmpeg/FFprobe on the host; no OS/container sandbox is implemented yet. Before hostile-media processing is considered hardened, both tools must run in a fail-closed OCI worker with no network, read-only root, non-root identity, dropped capabilities, no-new-privileges, seccomp/MAC, explicit resource ceilings, and only the exact read-only input plus per-run writable output mounts. The worker image must be immutable and digest-pinned. Missing runtime or any missing isolation control must stop processing; host fallback is forbidden.

An OCI container is defense in depth, not a VM. Kernel/runtime escape risk remains. Integration tests must verify host filesystem isolation, host-network isolation (including host loopback/gateway reachability), resource ceilings, cancellation, and cleanup before the worker can be treated as a release control. This local worker must have no network and is separate from the downloader/egress-gateway design.
