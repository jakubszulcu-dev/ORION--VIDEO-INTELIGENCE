# Local media worker sandbox specification

**Status:** Design baseline; not yet implemented. The current CLI still executes FFmpeg/FFprobe directly on the host. This document does not claim that hostile media is safely sandboxed today.

## Scope and trust boundary

The worker handles only local media probing and frame extraction. It must not have network access. URL acquisition and yt-dlp are separate future work and must not be added to this worker.

Use an OCI-compatible container runtime (initial candidates: rootless Podman or rootless Docker). Prefer rootless operation. A container is a defense-in-depth boundary, not a virtual machine; kernel/runtime vulnerabilities remain in scope.

The runtime and immutable worker image are trusted computing base components. The media file, its metadata, playlist/container references, and all parser output remain untrusted.

## Fail-closed contract

- Media commands must execute only through the sandbox adapter once sandbox mode becomes the supported default.
- If the configured runtime is absent, unavailable, misconfigured, or cannot enforce every required control, return a typed error before starting FFmpeg/FFprobe.
- Never fall back to host execution, even for convenience or tests.
- Require an immutable image reference in the form `registry/name@sha256:<64 lowercase hex characters>`. Mutable tags are not acceptable.
- Do not silently pull an image during a media-processing request. Image acquisition/verification is a separate setup operation.
- No Docker/Podman socket, host credentials, environment file, browser profile, user home, or unrelated workspace path may be mounted into the worker.

## Required container profile

Every worker invocation must enforce all of the following (exact runtime flags may differ, effective behavior may not):

- No network namespace connectivity: equivalent of `--network=none`; no DNS, TCP, UDP, host networking, or egress gateway for this local-only worker.
- Read-only container root filesystem.
- Non-root fixed numeric UID/GID; no supplementary host groups.
- Drop all Linux capabilities; enable no-new-privileges.
- Runtime default seccomp profile plus the strongest compatible mandatory-access-control profile available (for example AppArmor/SELinux); absence of a required profile must fail closed on supported production hosts.
- Explicit CPU quota, memory limit, memory+swap ceiling, PID limit, and open-file limit.
- Small bounded `/tmp` tmpfs with `noexec,nosuid,nodev`.
- Mount only the exact resolved input file read-only at a fixed in-container path.
- For frame extraction, mount only the newly created per-run output directory read-write at a fixed path. FFprobe receives no writable host mount.
- No devices, privileged mode, host PID/IPC namespaces, host root mounts, or runtime socket mounts.
- Fixed in-container executable paths and argument arrays; no shell, user-controlled entrypoint, or inherited host environment.

Initial resource-profile values to validate against the supported media corpus before implementation: 2 GiB memory, 2 CPU quota, 32 PIDs, 256 open files, and 64 MiB temporary filesystem. These are engineering starting points, not proof that all media will fit; document any later adjustment and keep independent application-level byte, pixel, duration, output, and wall-clock ceilings.

## Host-side process lifecycle

- Resolve and validate the source as a regular file before mounting it; reject symlink substitution and re-check file identity/size immediately before launch.
- Create a unique run directory with restrictive host permissions. Mount only that directory as writable.
- Keep host-side stdout/stderr draining bounded. Container output must not bypass existing 4 MiB FFprobe stdout, 1 MiB FFprobe stderr, and 8 MiB FFmpeg stderr ceilings.
- Enforce one wall-clock deadline across probe and extraction. On timeout or output-limit breach, terminate the container itself, wait for termination, and verify cleanup; killing only the local runtime client is insufficient.
- Remove only the application-created run directory on failure. Never delete or recursively modify the user-selected parent directory.
- Record runtime name/version, immutable image digest, effective resource profile, exit status, and timeout/limit outcome in non-sensitive diagnostics. Never record raw media or credentials.

## Image supply chain

- Add a dedicated, minimal worker image only after selecting a maintained base image by digest.
- Pin the base image by digest and pin OS package versions; install only FFmpeg/FFprobe and required runtime libraries.
- Build reproducibly in CI, scan dependencies/image layers, produce an SBOM, and publish/record the final image digest.
- Verify the digest before execution. Do not trust a tag, a user-supplied image from an arbitrary registry, or an image that can change between runs.
- The worker image must contain no shell requirement for normal operation, package manager use at runtime, downloader, Python application secrets, or cloud SDK credentials.

## Verification gates

1. Unit-test command construction: every required isolation option is present; forbidden options (privileged, host network, host PID/IPC, writable root, extra mounts, devices) are absent.
2. Test image reference validation and reject tags, malformed digests, whitespace, and unexpected registry syntax.
3. Test missing runtime, daemon/socket failure, unsupported isolation flags, image mismatch, and timeout. Every case must fail closed without invoking host FFmpeg/FFprobe.
4. Integration-test with a real pinned worker image: prove input is readable but not writable; unrelated host files and parent directories are inaccessible; output is writable only in the per-run mount.
5. Prove the worker cannot reach host loopback services, host-gateway addresses, or external destinations. The isolated namespace may have its own loopback interface; it must not expose host services.
6. Prove CPU, memory, PID, file-descriptor, temporary-space, wall-clock, stdout/stderr, and output-byte limits terminate work and clean up correctly.
7. Test cancellation and cleanup when the runtime client is interrupted, not just when FFmpeg exits normally.
8. Run hostile and malformed media regression cases; obtain an independent security review before treating this as a release control.

## Explicit non-goals

This local worker is not the future downloader sandbox. Do not add yt-dlp, URL fetches, proxy configuration, browser cookies, authentication, DRM/paywall handling, model calls, cloud upload, or transcription here. A separate downloader worker and enforced egress gateway must satisfy ADR-007/008 before network acquisition is enabled.
