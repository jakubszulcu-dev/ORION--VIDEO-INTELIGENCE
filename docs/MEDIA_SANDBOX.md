# Local media worker sandbox specification

**Status:** The candidate Podman command planner and host preflight are unit-tested but do not execute containers. The current CLI still executes FFmpeg/FFprobe directly on the host. Do not pass untrusted media to that CLI or treat the planner as a live sandbox.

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

- No external network connectivity: equivalent of `--network=none`, with no external interfaces/routes, DNS, TCP/UDP egress, host networking, or egress gateway. A private loopback interface may exist inside the isolated namespace; it must not expose host loopback services.
- Read-only container root filesystem.
- Non-root fixed numeric UID/GID; no supplementary host groups.
- Drop all Linux capabilities; enable no-new-privileges.
- Runtime default seccomp profile must be active; `seccomp=unconfined` is forbidden. Apply AppArmor/SELinux confinement when supported and enabled by the host. Record the effective profile/label; do not silently downgrade. A production profile for arbitrary hostile media must fail closed if its required LSM policy is unavailable.
- Explicit CPU quota, memory limit, memory+swap ceiling, PID limit, and open-file limit. Verify that the runtime actually enforces these limits through the host cgroup configuration; reject configurations that merely accept flags without enforcing them.
- Small bounded `/tmp` tmpfs with `noexec,nosuid,nodev`.
- Mount only the exact resolved input file read-only at a fixed in-container path.
- Prefer streaming frames over stdout into a bounded host spool, with no writable host bind. The earlier writable per-run bind is now a diagnostic profile, not a production byte ceiling. FFprobe receives no writable host mount.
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


## Runtime capability caveats

Runtime selection must be based on verified host capabilities, not the presence of a `docker` or `podman` executable alone. Docker documents that rootless mode runs both daemon and containers in a user namespace, reducing daemon privilege; however, Docker's current rootless limitations state that cgroup resource controls require cgroup v2 with systemd and that AppArmor is unsupported in rootless mode. Therefore the preflight must verify cgroup enforcement and the available LSM policy separately. Do not assume rootless Docker can satisfy every host's security profile.

References:
- Docker rootless mode: https://docs.docker.com/engine/security/rootless/
- Docker rootless known limitations: https://docs.docker.com/engine/security/rootless/troubleshoot/#known-limitations
- Docker seccomp profiles: https://docs.docker.com/engine/security/seccomp/
- Docker daemon attack surface: https://docs.docker.com/engine/security/


## Worker image baseline investigation — 2026-12-07

A Debian stable/Trixie-based worker is the current candidate, but no base image digest or final image has been selected.

- Debian's package tracker lists FFmpeg `7:7.1.6-0+deb13u1` in Trixie's stable-security repository as of 2026-12-05: https://packages.debian.org/trixie/amd64/ffmpeg
- Debian's security tracker reports CVE-2026-144456 fixed in FFmpeg 7.1.6 for Trixie, while the Bookworm package line is still listed as vulnerable: https://security-tracker.debian.org/tracker/source-package/ffmpeg
- Therefore, do not build this worker on Debian Bookworm/FFmpeg 5.1.x. Use a maintained Trixie security package line and pin the exact package/dependency set against a dated Debian snapshot during the image build.
- Registry search/index pages returned inconsistent or stale Debian image digests during this review. No digest is copied from those pages. Resolve the live OCI manifest in the build pipeline, verify its architecture and digest, and commit the exact result before accepting the base image.
- This is a candidate direction, not an accepted immutable image. No image has been built or scanned yet.

## Candidate Podman command planner

`src/orion_video/oci_plan.py` constructs only a rootless Podman **create** argument list.
It does not create, start, or inspect a container and is not connected to the existing CLI.
The planner fixes the executable and in-container paths, rejects mutable/unqualified image
references, disables pulls and network access, and requests restricted namespaces and resource
limits. The single staged input must be private and is bound read-only. Only frame extraction
receives a writable bind, which must be a fresh, empty private output directory. Both binds
are nonrecursive. The keep-id mapping lets a dedicated rootless worker use its own private
staging files under a fixed non-root UID/GID inside the container.

The caller must stage and protect both paths inside an application-owned directory; the
planner's path checks are not a race-proof bind guarantee. Before starting any media work,
the runtime adapter still needs to verify the local rootless runtime, the pinned image and
effective OCI configuration (including no implicit device/volume/credential mounts, active
seccomp/LSM, delegated cgroup limits, and the actual bind identities). It must verify real
network/filesystem/resource isolation on the supported host and confirm container removal
on timeout/cancel. No worker image or approved runtime host is selected yet.

Flag reference: [Podman create documentation](https://docs.podman.io/en/latest/markdown/podman-create.1.html).

## Host preflight and candidate build inputs — 2026-12-07

`src/orion_video/oci_preflight.py` calls only local `podman info` on a non-root Linux host,
limits its output and wait time, and rejects remote/rootful Podman, insufficient cgroup
controllers, disabled seccomp, or absence of both AppArmor and SELinux. A separate validator
checks CPU, memory, swap and PID values supplied by the future trusted kernel-side canary.
Ordinary unit tests do not attest a particular kernel, container, or security profile.
The development host did not have Podman; the actual preflight rejected it without starting
any media process. The host-path CLI is unchanged.

Candidate pins (Linux/amd64 only; these are build inputs, not an approved worker image):

- Docker Official Image `debian:trixie-20261123-slim`: index
  `sha256:8aa5a7bf5a1955bddbe7d74fcdd0b91ab30e74362a8b73af672b0481b35b44a0`,
  Linux/amd64 manifest
  `docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d`.
  Fetched both manifest responses from the registry and checked their byte digests.
  The subsequent fetch of the config blob timed out, so layers and config were not verified.
- Package archives: Debian and Debian Security snapshots at `20261207T000000Z`,
  suites `trixie` and `trixie-security`. Both InRelease signatures verified against the
  installed Debian archive keyring.
- The security index obtained at its plain URL did not match the hash in InRelease.
  Rejected it; fetched the immutable by-hash index and verified SHA-256
  `bb9c0715a28d6e85ce607e1489b46f50e167185f10778f78a60a91a413ca97ca`.
  That verified index records FFmpeg `7:7.1.6-0+deb13u1`, amd64, package SHA-256
  `163a972a27fd8d268f6ffbaceca82fd3be0bcb47b1150fbdd0377867862384b3`. The downloaded
  package matched the checksum and reported the expected package, version and architecture.
- Next gate: build from these or newer independently verified inputs, confirm the full
  dependency set and the final image digest, generate an SBOM, and test actual container
  isolation and termination on a supported rootless Podman runner. Never replace a
  checksum mismatch with an unchecked download or weaken the runtime checks.

Primary sources: [Podman info](https://docs.podman.io/en/v4.9.3/markdown/podman-info.1.html),
[Docker Official Image: Debian](https://hub.docker.com/_/debian),
and [Debian Security snapshot](https://snapshot.debian.org/archive/debian-security/20261207T000000Z/).

## Synthetic-only build and runtime diagnostic

The candidate `packaging/media-worker/Containerfile` installs the exact FFmpeg version
from fixed Debian snapshots using the base image's Debian archive keyring. It forces index
fetches by hash; only historical metadata expiry is disabled for these dated paths.
`OCI smoke (synthetic media)` runs only on selected pushes to `bootstrap/v1`. Its build
stage uses network access for public packages; the test worker runs without network.
The image is local to the runner and is not published. Package inventory in CI is not a
complete SBOM, and the candidate is not yet a production image.

`scripts/oci_smoke.py` uses worker plan flags and a generated 16x16, four-frame sample.
It validates effective kernel controls, read-only input, writable output, unrelated
file invisibility, a closed host loopback path, and removal after timeout. It fails on
missing privileges or absent enforcement instead of switching to host FFmpeg. It is
not the runtime adapter and does not assert a hard filesystem byte quota, strong
staging or full external network coverage. It must not be used with user media.


## Candidate production staging and output design

`oci_staging.py` stages a stream already authorized by the caller inside a dedicated
worker-owned 0700 directory. It avoids traversing untrusted staging ancestors, does
not accept an upload filename as a path, caps accepted bytes, and rechecks input and
directory identities before create. Keep staging alive until the OCI job is removed.
It is not a general guarantee against other processes using the same worker UID.

`plan_frame_stream` sends fixed multipart JPEG framing over stdout, with no writable
host bind. `collect_frame_stream` limits the total bytes in a private spool, including
the frame headers, and exposes no partial bytes when that ceiling is crossed. The future
runtime owner must drain diagnostic output concurrently, enforce the deadline, stop and
remove the container on overflow, and validate frame structure, count, timestamps and
exit status before publishing results. The legacy bind-based smoke test is diagnostic only.

Hosted OCI run 47805192924 built the candidate image and inventoried FFmpeg
`7:7.1.6-0+deb13u1`. Its media test did not run because the rootless Podman preflight
reported no available AppArmor/SELinux enforcement. Do not waive this gate.

## Fedora-only synthetic diagnostic

Use a dedicated non-root x86_64 Fedora account, rootless Podman and SELinux in
`Enforcing` mode. From this checkout run the read-only readiness check first:

```sh
PYTHONPATH=src python3 -m orion_video.fedora_readiness
```

If readiness passes, build the local candidate from pinned inputs and run the test.
The build fetches public dependencies; the diagnostic container has no network and
cannot pull an image. The scratch directory is private and disposable.

```sh
scratch=$(mktemp -d)
/usr/bin/podman --remote=false build --platform linux/amd64 --iidfile "$scratch/worker.iid" \
   -f packaging/media-worker/Containerfile packaging/media-worker
PYTHONPATH=src python3 scripts/oci_smoke.py --fedora "$scratch/worker.iid"
```

`--fedora` checks readiness before reading the image ID. It requests
[private relabeling](https://docs.podman.io/en/stable/markdown/podman-create.1.html)
only for the diagnostic's freshly generated synthetic input and empty output
directories. It does not modify user paths, the production planner, or global
SELinux policy. It requires a running process label with `container_t` and an MCS
category pair. This mode does not verify
production image approval, rootless worker integration, a byte ceiling on the
diagnostic bind, or real media. Never disable enforcement to obtain a pass.

### Two-container SELinux separation

After the above smoke succeeds, on the **same Fedora account and candidate image**:

```sh
PYTHONPATH=src python3 -m scripts.fedora_mcs "$scratch/worker.iid"
```

This separate diagnostic makes two disposable text markers and starts two
concurrently live containers, each with a read-only private own bind and a
read-only peer bind without relabeling. It compares process and file labels,
requires both to read their own exact marker, and accepts only a permission denial
for the peer. A missing file, unavailable runtime, or equal MCS categories is
not a pass. Both diagnostic containers must be removed before success is printed.
The extra peer bind is for this controlled negative test only, never for a real
worker. See the [Podman bind options](https://docs.podman.io/en/stable/markdown/podman-create.1.html).
No production workflow, media handling, or release setting changes in this patch.
