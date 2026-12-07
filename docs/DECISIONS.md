# Architecture Decision Record

## ADR-001 — Independent repository

**Status:** Accepted

Build ORION Video Intelligence as an independent project. Do not couple it to PROJECT-ORION-V2 until the video system has a tested, stable interface and the user explicitly approves integration.

## ADR-002 — Evidence-first outputs

**Status:** Accepted

Material findings must cite timestamps and evidence type. Separate direct observation, transcript content, inference, and uncertainty. A transcript alone cannot prove what is visually present.

## ADR-003 — No paid provider by default

**Status:** Accepted

The first implementation path must be usable without paid API credentials. Cloud providers are optional adapters and require explicit selection and cost awareness.

## ADR-004 — Provider-neutral architecture

**Status:** Accepted

Avoid binding the core pipeline to a single model vendor. The initial target is ChatGPT-compatible workflows, but the service boundary must allow alternative providers.

## ADR-005 — Upstream reuse is license-aware

**Status:** Accepted

The reference repository bradautomates/claude-video declares MIT. Reuse is legally possible subject to retaining copyright and license notices. Prefer independently designed interfaces and selective, reviewed reuse over blind copying.

## ADR-006 — Phase-gated implementation

**Status:** Accepted

Start with documentation and threat boundaries. Add ingestion, media processing, transcription, analysis, and integrations in separately testable phases. No live external actions or hidden uploads.


## ADR-007 — Network acquisition requires transport-level SSRF enforcement

**Status:** Accepted

A user-supplied URL validator is necessary but insufficient for safe downloader integration. Extractors may follow redirects and request manifests, segments, and CDN resources whose URLs are derived from remote content. DNS preflight alone is also vulnerable to rebinding/TOCTOU if the transport resolves the hostname again at connection time.

Therefore, the application must not invoke yt-dlp or any network downloader until every outbound connection is constrained at the transport or OS egress boundary. The control must validate the actual destination IP at connection time and revalidate redirects and subsequent requests. Until then, only the offline URL intake validator is available; network download remains disabled.


## ADR-008 — A configured downloader proxy is not an enforced egress boundary

**Status:** Accepted

A downloader's proxy setting alone is not a security boundary. yt-dlp's own networking tests demonstrate that a request can explicitly override a configured proxy with `None`, and that supported handlers honor `no_proxy` exclusions. Its documented CLI also permits an empty proxy value to select direct connections.

References:
- yt-dlp networking tests: https://github.com/yt-dlp/yt-dlp/blob/master/test/test_networking.py
- yt-dlp network options: https://github.com/yt-dlp/yt-dlp#network-options

Therefore, do not enable URL downloading merely by setting yt-dlp's `proxy` option.

The required v1 design is a defense-in-depth egress boundary:

1. Run the downloader in a dedicated isolated worker (container or network namespace) with no direct outbound route. Firewall policy must permit outbound traffic only to a dedicated local egress gateway; direct TCP, UDP, and DNS from the worker must be denied.
2. The gateway must accept only the required HTTPS tunnel form (initially TCP port 443), apply an extractor-specific hostname policy, resolve all A/AAAA answers, reject any non-global address, and connect to a vetted numeric IP without resolving the hostname again.
3. Every new destination used by redirects, extractor requests, manifests, CDN endpoints, and media segments must pass through the same gateway and be independently checked. The network sandbox, not yt-dlp configuration, prevents per-request proxy overrides and no-proxy rules from bypassing the gateway.
4. Unknown destination hosts fail closed. Begin with a narrow source profile (potentially one extractor) rather than a permissive catch-all list.
5. The downloader receives no browser cookies, account credentials, user config, plugin directories, remote components, or file-URL permission. Authentication, DRM, paywall, and access-control bypass remain out of scope.
6. Before enabling the adapter, add integration tests proving that direct sockets and proxy-bypass attempts cannot escape, redirects to loopback/private/link-local/reserved IPv4 or IPv6 are blocked, DNS rebinding cannot change the connected IP, and manifest/segment destinations are checked.

Until this boundary is implemented and independently reviewed, URL acquisition remains disabled. A normal HTTP/SOCKS proxy configured inside yt-dlp is insufficient.


## ADR-009 — Local media parsing must run in a fail-closed isolated worker

**Status:** Accepted

FFmpeg and FFprobe parse complex, attacker-controlled media. Restricting FFmpeg protocols to `file` prevents network fetches through local manifests but does not confine filesystem access, CPU, memory, process creation, or parser vulnerabilities. The current host-process implementation is therefore suitable only for controlled local use, not a claim of safe hostile-media isolation.

Before the local media pipeline is treated as hardened, execute both tools in a dedicated OCI worker with no network, read-only root filesystem, fixed non-root UID/GID, all capabilities dropped, no-new-privileges, seccomp/MAC controls, and explicit CPU, memory, swap, PID, file-descriptor, tmpfs, and wall-clock limits. Mount only the exact source file read-only and the per-run frame directory read-write. Require an immutable worker image digest, bounded host-side output capture, reliable container termination, and cleanup limited to the run directory.

The worker must fail closed when the runtime, image, or any required isolation feature is missing. It must never fall back to host FFmpeg/FFprobe execution. Prefer rootless Podman or rootless Docker; assess the runtime daemon and host kernel as part of the trusted computing base. An OCI container is not a virtual machine and does not eliminate kernel escape risk.

The worker is local-only and must have no network. URL acquisition remains a separate component governed by ADR-007 and ADR-008; do not add yt-dlp or network egress to this worker.

Acceptance criteria and test matrix are maintained in `docs/MEDIA_SANDBOX.md`. This ADR is a design decision; implementation and verification are still pending.
