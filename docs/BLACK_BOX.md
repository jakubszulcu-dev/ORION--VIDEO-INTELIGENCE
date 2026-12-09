# ORION Video Intelligence — Black Box

This file is the durable handoff log for future AI agents and contributors. Update it whenever a meaningful decision, failure, test result, or implementation change occurs.

## Browser parity audit and local evidence export — 2026-12-09

- The original /watch-inspired goal was timestamped visual and audio evidence for ChatGPT, from a local video or a supported link. Browser release a7a6dd9 verifies sampled frames, caption-file import, optional frame OCR, and local JSON reports; this is not visual scene understanding or speech transcription.
- Added explicit text-only export with playback positions, frame metrics, cached OCR, and imported captions. Export bounds and labels source text as data, and includes no images or audio. The browser does not share it automatically. Tested with the existing media suite and three additional evidence tests (12 passed).
- Remaining acceptance: direct public link import without a server-side media proxy, timestamped on-device speech transcription, semantic image analysis, and testing on physical iPhone/Android. Keep the offline/local rule, do not add a remote inference service, and verify any pinned local ASR runtime with permitted Polish/English audio and a network trace before offering it.


### Browser verification of candidate 661b4ff — 2026-12-09

- Headless Chromium at a 390 × 844 viewport: built-in H.264 example exported the expected TXT, including the 20 s timestamp and no image data. Existing and new unit tests: 12 passed.
- Public-media files were explicitly downloaded before use and passed through candidate's real local file picker and JSON report. After page load, zero HTTP requests during import, analysis and export: [MDN Flower WebM](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.webm) 5.059 s at 960 × 540 and 3 frames; [MDN Flower MP4](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4) 5.055 s at 960 × 540 and 3 frames; [MDN Rabbit MP4](https://mdn.github.io/learning-area/html/multimedia-and-embedding/video-and-audio-content/rabbit320.mp4) 7.8 s at 320 × 240 and 4 frames; [Sintel excerpt](https://raw.githubusercontent.com/mdn/shared-assets/main/videos/sintel-short.mp4) 120 s at 720 × 306 and 12 frames. Separate cloud Chrome check on the publicly deployed baseline passed Flower WebM (frames at 0, 2 and 4 s).
- Replacing the existing public deployment was blocked pending explicit approval. Live remains on the previous release; no production URL or security changes were made by candidate. Test here is not acceptance on a physical device.


- **Published after explicit approval:** AppDeploy snapshot `1796789184881`, same public URL, READY; frontend and network QA reported no errors. Independent live Chromium smoke (390 × 844) returned HTTP 200, analyzed the example into 3 frames, downloaded `orion-do-analizy.txt`, found the 20 s evidence timestamp and confirmed that no image data appeared in TXT. Not a physical iPhone test. The only AppDeploy advisory was that the test manifest has 6 scenarios rather than the suggested 3–5.


## Current handoff: backend evidence, iPhone acceptance ahead — 2026-12-07

- Mobile prototype `ae0d2a3a54de2b5832f414010750cf6552969a2d` passed
  [45 Python and 12 JavaScript checks](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/47843591409).
  A lost reply and reconnect recover the same example report/job by ID. This is
  a loopback Fetch test, not the Safari end-to-end.
- Offline FFmpeg diagnostic build succeeded; the real Fedora smoke stopped at
  the SELinux label check before FFprobe or frames. Rootless Fedora readiness and
  the earlier bare Debian MCS result remain distinct. See the [bounded test log
  summary and guarded label-parser follow-up](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/blob/2916ae426f9efe8b089e3d9bffb4d0ee697e18d5/docs/BLACK_BOX.md#ffmpeg-diagnostic-image-built-selinux-smoke-stopped--2026-12-07).
- For owner acceptance follow `docs/PRIVATE_IPHONE_ACCEPTANCE.md`. Don't class
  any build, unit test, or synthetic report as a working end-to-end iPhone product.
  `main` remains untouched. Follow-up priority: rerun diagnostic label check with
  escaped evidence; then verify isolated frames and join the private owner flow.



## Frame-output acceptance prerequisite — 2026-12-07

- Added `frame_packets.index_packets`: parses the fixed FFmpeg 7.1 MPJPEG wrapper
  without decoding images or exposing partial results. It requires exact
  boundaries, bounded length and packet count, and JPEG start/end markers.
  Returns offsets only after the whole bounded spool checks out. Five targeted
  tests passed; not yet wired to live worker stdout or the Safari report.
- Packet framing follows the [FFmpeg 7.1 muxer](https://ffmpeg.org/doxygen/7.1/mpjpeg_8c_source.html).
  Still validate image dimensions, genuine frame timestamps, process exit and
  container removal before making reports visible to the user.



## iPhone acceptance and offline FFmpeg recovery — 2026-12-07

- Jakub explicitly selected Safari on his iPhone as the product acceptance device.
  `docs/PRIVATE_IPHONE_ACCEPTANCE.md` records evidence and required gates. Continue
  independently in approved reversible scope, use a testable claim, fix the root
  cause, and capture exact evidence/next steps. No unrelated project or main edits.
- The separate mobile branch has static Safari resume evidence (self-reported)
  and local SQLite HTTP fixtures. Synthetic job changes are at `13f7828aed0a5b85ac15d6b52a5802ff8741fc6b`.
  Prototype CI 47842312345 passed (44 Python tests, 12 JavaScript tests); keep this
  distinction: example reports are not analysis output.
- Verified ORION readiness and two-container own/peer separation on a disposable
  x86_64 Fedora 45 guest in TCG (SELinux Enforcing, Podman 6.1.3, explicit delegation
  on the unprivileged transient service). Debian base manifest
  `sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d`.
  That experiment had no FFmpeg, no real media upload and no new hosted runner.
- For offline FFmpeg, verified 207 signed-snapshot package hashes; package list
  SHA-256 `7880dcd3f978f5928dbf8271a4868fe63f1c34f6a65cb61e8c8d3755c50ef3cf`.
  First build exited 100 because APT used a nonabsolute package pathname. Reproduced
  with `--no-download`; omitting the flag yielded valid full package paths in an
  isolated dry run. The guest has no NIC and Podman build uses `--network=none --pull=never`.
  Corrected retry: APT configured the pinned FFmpeg version; build reached its 220s
  deadline before emitting an image ID (exit 124). The next isolated run uses the
  same inputs and a bounded 440s build, without extending worker timeout controls.
  Wait for real runtime evidence before updating the acceptance status.



## Two-container SELinux preparation — 2026-12-07

- Added `scripts/fedora_mcs.py` and five userspace tests. It checks matching own file/process labels, different live MCS pairs, readable own markers, an actual permission denial on the peer, and confirmed cleanup. It takes only the locally built candidate image ID, not user media.
- All five targeted unit tests passed on the cloud computer. The real command stopped before reading the image ID because `getenforce` is unavailable. Runtime results on Fedora remain pending.
- First run Fedora readiness, then the synthetic worker smoke, then the two-container test documented in MEDIA_SANDBOX. The real upload/release settings remain unchanged.


## Safari handoff and Fedora smoke preparation — 2026-12-07

- Jakub reported completing the Safari demo resume check on iPhone. This is self-reported, not a device log. No real media was sent. The separate prototype HTTP runs at `5c8656ec5e2cfbcff90cc866479529a03ae2b457` passed (prototype run `47822166966`).
- Added an opt-in Fedora smoke mode for the generated fixture only. Six userspace tests passed. The managed cloud command stopped before reading the image ID because `getenforce` is unavailable. Actual SELinux mount labeling, cgroups, FFmpeg and removal have not been verified on Fedora.
- Next: use the documented Fedora readiness command, then build and run the synthetic smoke. Require a separate two-container MCS check and remaining production isolation gates before processing untrusted media.


## Fedora readiness command — 2026-12-07

- One read-only first check for the Acer Fedora guest, run from the project root
  as the regular guest user: `PYTHONPATH=src python3 -m orion_video.fedora_readiness`.
- It checks architecture, actual host SELinux mode and rootless Podman capabilities
  without any network use, package installation, image download or container start.
  `HOST_READY_FOR_SYNTHETIC_PROBE` is host readiness only, not a media or isolation pass.
- Four unit tests passed locally. This development environment fails closed because
  `getenforce` is absent. The intended Fedora VM and live container remain untested.
  See the [Red Hat mode documentation](https://docs.redhat.com/en/documentation/red_hat_enterprise_linux/8/html-single/using_selinux/index).
- The iPhone prototype was updated separately on `prototype/iphone-resume` at
  `519d93f` (cancellation and synthetic report). No real upload is enabled.

## SELinux review checkpoint — 2026-12-07

- Reviewed two independent design rounds for the Fedora/Podman test, not a live
  attestation. Checked branch `21eccb6`: separate private staging and bounded
  stdout-only FFmpeg components exist; the planner does not yet request a private
  SELinux relabel. The current CLI and actual supported-host test are unchanged.
- Prefer two independent 0600 copies of the tiny synthetic film (not hard links),
  one per diagnostic container, under worker-owned staging. Keep the two
  diagnostic containers' labels reserved at the same time for the cross-read
  test, record and check their actual categories, and do not infer isolation
  from labels observed only in separate runs. Use safe cleanup for both.
- Require host `Enforcing`, rootless Podman and available cgroup controls;
  compare effective process context with the runtime's process label and
  the correct private file label. Positive control: the worker reads its own
  copy. Negative control: another category cannot read it without relabel.
  Distinguish an SELinux denial from ordinary path, UID or permission failure.
  If attribution is unclear, record inconclusive. Do not disable policy/audit rules.
- The production frame-stream plan is different from the diagnostic: it has only
  the read-only input bind and no writable host bind. Validate mounts and cleanup
  separately. A temporary second read-only bind is allowed only in the synthetic
  negative-control fixture. Check the real tool version and actual per-job labels.
- Relabel only application-created, private copies; never the parent tree or home
  directory. [Podman create documentation](https://docs.podman.io/en/latest/markdown/podman-create.1.html)
  supports the private bind relabel setting. Exact behavior, network isolation,
  cgroups, real container cleanup and supported Fedora host remain unverified.

## KVM probe and supported-host decision — 2026-12-07

- The [first runner probe](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/47806178161)
  returned EACCES. The [second probe](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/47806285108)
  confirmed that `/dev/kvm` exists as `root:kvm 0660`, but the runner account is not
  in `kvm` and passwordless group-scoped sudo is unavailable. Neither probe booted
  an OS or changed device permissions. Close the accelerated hosted-QEMU path for
  this runner; this is not a claim about all GitHub runner configurations.
- Preferred next test host: an x86_64 Fedora guest or standalone host with SELinux
  enforcing, at least 4 GiB RAM as a practical starting budget, and a non-root
  systemd user session. Measure `getenforce`, rootless Podman preflight and the
  effective container cgroup and LSM state before any media smoke test.
- Verify the official Fedora image checksum and signature if a VM needs to be
  provisioned. The official download page lists Fedora Cloud 45 as current.
- Consider a private SELinux relabel only on ORION-created, private staging paths
  after validating their identity. Never relabel a home directory or turn labeling
  off. Prefer the no-writable-bind frame stream for the eventual runtime.
- GitHub documents no support guarantees for nested virtualization. Sources:
  [GitHub runner documentation](https://docs.github.com/en/actions/concepts/runners/github-hosted-runners),
  [Fedora Cloud images](https://fedoraproject.org/cloud/download/),
  [Podman volume labeling](https://docs.podman.io/en/latest/markdown/podman-run.1.html).
- No deployment, hardware connection, registration of a personal machine as a runner,
  or test on real user media took place.

## Latest checkpoint — 2026-12-07, tested build, private staging and bounded stream

- OCI run [47805192924](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/47805192924)
  on `2a5e25e` successfully built the local worker image and inventoried packages;
  FFmpeg `7:7.1.6-0+deb13u1` was installed. Podman again reported neither AppArmor
  nor SELinux, so the real media isolation test did not start. No gate was bypassed.
- Added private staging for already-authorized binary streams. It rejects unsafe
  ancestors, enforces an input byte ceiling and exposes a pre-create identity check.
- Added a candidate stdout-only frame plan and byte-limited private spool. No writable
  host bind is needed for this path. Oversized streams fail without exposing a partial
  result. Neither component is wired into the production CLI.
- Local tests: 153 passed, including a real FFmpeg synthetic stdout test and its
  over-budget rejection; Ruff passed. This does not attest the Podman path.
- Next: find a supported rootless Podman host with a verified effective LSM policy
  (for example SELinux enforcing), run the actual canary, and wire fail-closed
  process lifecycle, stream validation, and cleanup. No uploads, deployment, or merge.

## Hosted-runner outcome — 2026-12-07

- OCI smoke run [47805087077](https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/47805087077)
  on `970ccd8` called real rootless Podman. The preflight rejected the runner because
  Podman reported neither AppArmor nor SELinux; image build and container smoke steps
  did not run. This is a fail-closed result, not a passed isolation test.
- Reordered the diagnostic so the public-package build can produce separate evidence
  before the isolation gate. The gate remains mandatory before starting the media
  container. Do not waive it to obtain a green CI result.

## Latest checkpoint — 2026-12-07, synthetic OCI smoke test

- Started from `2c32cf7c8cbe901bd6cbbac563f829fc7665c211` after review identified
  the remaining effective-policy, staging and output-byte gates. Do not merge main.
- Added a candidate Containerfile pinned to Debian and FFmpeg inputs, with Debian
  signature verification enabled. Added a synthetic-only Podman smoke test and a
  push workflow for the working branch. It measures effective cgroups, security
  status, bind and loopback isolation; it checks FFprobe/frames and timeout removal.
- The smoke job neither deploys nor pushes an image, consumes no private media,
  and does not change the default CLI path. The temporary local image ID is
  diagnostic evidence, not an approved registry digest or final supply-chain lock.
- Remaining release gates: verified final image digest and SBOM, real-run results,
  race-resistant private staging, a hard output-byte ceiling, and production
  runtime integration. Until then do not accept phone uploads or untrusted media.
- The development workspace still lacks Podman and a visible cgroup hierarchy.
  Evaluate the dedicated workflow run on the exact commit before reporting live
  isolation as verified. Local FFmpeg fixture produced four frames.

## Latest checkpoint — 2026-12-07, Podman host preflight and build inputs

- Resumed from `a710d1a678861dfd4d864444d34298d2a69c9e08`; push CI `47795002511`
  and PR CI `47795012533` both passed with 93 tests on that baseline.
- Added a bounded, local-only Podman host preflight and a validator for effective cgroup
  measurements. The actual preflight rejected this development host (no Podman);
  live OCI isolation was not tested. No fallback or CLI behavior was added.
- Added 39 tests; local suite: 132 passing, Ruff clean. The Podman tests use synthetic
  replies and small subprocess fixtures, not a real container.
- Recorded the digest-verified Debian OCI base manifest and signed Debian package
  metadata in `docs/MEDIA_SANDBOX.md`. A mismatched index was rejected; the by-hash
  copy matched the trusted Release metadata.
- Next: build and SBOM the final image, verify the real Podman runtime and effective
  container checks, and implement fail-closed create/start/stop/remove logic before
  wiring anything to the CLI. Draft PR only. No deployment, merge or user media.

## Latest checkpoint — 2026-12-07, candidate OCI command planner

- Scope: a private single-user iPhone workflow. Keep draft PR #1 unmerged and
  `main` unchanged; no deployment, external media transfers, or paid services.
- Starting head `70ff0685a5bb34c3ded5d597999b9eaeddc9318d`: push CI `47788618067`
  and PR CI `47788627980` both succeeded. Gmail failure notices were for older commits.
- Added a standalone, non-executing Podman command planner with a digest-only image
  reference, fixed FFmpeg/FFprobe entry points and paths, and distinct probe/frame mount
  profiles. Added 32 tests covering the plan and rejected inputs.
- Local verification: all 93 tests passed (including the existing real-FFmpeg tests),
  Ruff passed, and the existing CLI help ran. These are not real Podman tests:
  the development environment has no Podman/Docker or visible cgroup filesystem.
- Next: verify/pin a maintained worker image and its build inputs, then implement the
  runtime preflight, effective configuration checks and create/start/stop/remove lifecycle.
  Prove isolation and cleanup on a supported host before connecting the planner to the CLI
  or accepting phone uploads. The current CLI remains host-only for trusted local media.

## Current verified state — 2026-12-07 00:35 UTC

- Repository: `jakubszulcu-dev/ORION--VIDEO-INTELIGENCE` (private).
- Default branch: `main`; implementation branch: `bootstrap/v1`.
- Initial repository contained only `README.md`.
- GitHub connector read/write access verified.
- Draft PR: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/pull/1
- PR remains draft and unmerged; `main` has not been changed. PR API snapshot at 2026-12-07 00:34 UTC: 103 commits, 21 changed files, 2,158 additions, 1 deletion.
- Latest verified CI commit: `21006843c609b7fedacd64004996b24d28df98d4`.
- CI runs `47723274701` (push) and `47723276982` (PR) completed successfully; 61 tests passed and Ruff passed.
- Audit snapshot before the audit-only commit: the 100 most recent workflow runs contained 42 successes and 58 failures. Those failures are historical intermediate commits; the current head has two successful runs. Do not describe the entire run history as green.
- Latest verified code-bearing commit: `53dfb98822f0d94850555eda9e00caf972215c39`; latest branch head is `21006843c609b7fedacd64004996b24d28df98d4`. `main` remains unchanged at `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- GitHub reports `protected=false` for both `main` and `bootstrap/v1`; branch protection/required status checks are not configured.
- Earlier Phase 1 baseline run `47691962533` and PR run `47691964908` passed with 20 tests; these are historical baseline results, not the current test count.
- CI installs FFmpeg/FFprobe and uses `actions/checkout@v7` and `actions/setup-python@v7` (Node 24 compatible).
- No API keys, paid services, URL downloading, transcription, model calls, or cloud uploads are configured or implemented.

## User goals and constraints

- Create an independent video intelligence system that can support ChatGPT-oriented workflows.
- Work from iPhone when necessary; keep user terminal steps short and one at a time.
- Avoid paid API usage at the start.
- Do not modify or integrate with PROJECT-ORION-V2 without a separate explicit decision.
- Keep media transfer to cloud providers explicit and opt-in.
- Do not merge the draft PR until the complete diff has been reviewed and the user explicitly approves the merge.

## Upstream reference

- Project: https://github.com/bradautomates/claude-video
- Upstream README describes a pipeline using yt-dlp, FFmpeg, native captions, optional transcription backends, and model-specific analysis engines.
- Upstream repository declares MIT License; required copyright and license notices must be retained for any reused portions.
- Upstream architecture is an agent skill, not a ready-made ChatGPT chat integration. ChatGPT use requires an external tool/service bridge or supported connector surface.
- This repository's own license has not yet been selected. Do not infer that the upstream MIT license applies to all project files.

## Important corrections / lessons

- The GitHub repository name is exactly `ORION--VIDEO-INTELIGENCE` (double hyphen and the spelling used in the URL). Searching for a normalized or corrected spelling returned no result.
- GitHub App settings showed broad repository access, but connector visibility still needed a repository-specific search. Do not infer access from settings alone; verify by reading the target repository.
- A normal ChatGPT conversation does not automatically gain local shell execution by copying an agent skill into chat.
- Never claim a repository change or test passed until the GitHub response or test output confirms it.
- A timeout applied separately to each FFmpeg process would permit total runtime to grow with frame count. Frame extraction is now performed in one FFmpeg process with one operation timeout.
- Frame outputs are written to a newly created per-run directory and FFmpeg is instructed not to overwrite existing files.
- Timestamp metadata is read from FFmpeg's `showinfo` output; do not substitute intended sample intervals for actual presentation timestamps.
- Local caption files are capped at 20 MiB.
- Ruff's import sorting depends on first-party package discovery. The project explicitly declares `orion_video` as first-party; avoid adding extra blank lines around imports.
- Keep URL acquisition out of the local-only phase; SSRF and redirect protections are mandatory before any URL ingestion is implemented.

## Phase history

### Phase 0 — Foundation

**Status:** Documentation, scope, architecture, and security baseline implemented on `bootstrap/v1`.

- [x] Confirm exact private repository and connector access.
- [x] Inspect initial repository state.
- [x] Create isolated working branch `bootstrap/v1`.
- [x] Inspect upstream license and architecture overview.
- [x] Add foundation documents and handoff log.

### Phase 1 — Local deterministic MVP

**Status:** Implemented and CI-verified on the draft PR.

- [x] Add local-only Python package and CLI.
- [x] Add ffprobe metadata inspection.
- [x] Add bounded frame extraction in one FFmpeg process.
- [x] Add a total probe-plus-extraction timeout, six-hour duration ceiling, per-run output directory, and no-overwrite mode.
- [x] Capture actual frame presentation timestamps from FFmpeg output.
- [x] Add SRT and common WebVTT parsing, including short timestamps and cue settings.
- [x] Cap local caption files at 20 MiB.
- [x] Add unit tests for parser, validation limits, extraction output isolation, and timestamp reporting.
- [x] Add synthetic media integration test and install FFmpeg in CI.
- [x] Upgrade CI actions to current Node 24-compatible major versions.
- [x] Verify initial Phase 1 baseline CI on commit `c61acf2d70d1f58590266b759fe1473536a151d7` (historical baseline).
- [ ] Complete review of all files in PR diff.
- [ ] Decide whether to mark PR ready for review; do not merge without explicit user approval.

## Test and verification log

- Phase 1 baseline: push run `47691962533` and PR run `47691964908` succeeded with 20 tests and Ruff.
- Phase 2 URL policy verification: commit `a3a35df293faed2585194a2012148eca33c99b4a`, run `47694237123`, 42 passed in 1.26s, Ruff passed.
- Local media hardening: final commit `4322d62947a235f8f286d1b7f44058a11491afce`, push run `47695271145` and PR run `47695276411`, 45 passed and Ruff passed.
- CI debugging lesson (2026-12-06): Ruff `I001` required standard-library imports before `collections.abc`, plus exactly one blank line after the import block in this file. Ruff `FURB188` then required `str.removesuffix('.')` rather than a conditional slice. The exact CI log was used for each correction; no `noqa` suppression was added.
- Added source URL tests for empty fragments, repeated trailing dots, a single valid DNS root dot, private IPv6 answers, and mixed public IPv4/private IPv6 answers.
- DNS preflight uses the platform `getaddrinfo`; it currently has no application-enforced hard timeout and may block. This limitation is documented. The validator remains preflight only.
- The synthetic media integration test executes against an FFmpeg-generated 3-second test clip; CI explicitly installs FFmpeg/FFprobe.
- Earlier Ruff failures and their causes were fixed: a nested `with` statement, import ordering/extra blank line. The final verified commit is green.
- No model calls, URL downloads, transcription, or cloud uploads are implemented.

## Known limitations / follow-up

- Frame extraction is local-only; URL acquisition is not implemented.
- FFmpeg/FFprobe are external system dependencies and are installed only in CI, not by the Python package.
- The parser supports common SRT and WebVTT cue forms; it is not intended to implement every WebVTT feature (for example, full styling/region semantics).
- The CLI has not yet been exercised against a broad corpus of real-world codecs, variable-frame-rate videos, unusual stream layouts, or malformed media.
- Before URL ingestion, add scheme allowlisting, DNS/IP and redirect revalidation, private/local address blocking, size/duration caps, and explicit source-policy checks.
- Before cloud/model integration, add explicit consent, provider/data-retention disclosure, credential handling, and cost ceilings.
- For hostile media, consider running FFmpeg in an OS/container sandbox with CPU, memory, filesystem, and network restrictions.

## Handoff rules

1. Read this file before making changes.
2. Verify branch and repository state before writing.
3. Never commit secrets, media samples containing personal data, or provider credentials.
4. Keep the default path free of paid calls and hidden uploads.
5. Record exact commands, outputs, test results, and commit SHAs after implementation.
6. If a change affects architecture, security, cost, or data retention, update the relevant ADR and this log.


## Phase 2 progress — 2026-12-06

- Added `src/orion_video/source_policy.py` and `tests/test_source_policy.py`.
- URL intake accepts only HTTPS URLs on the exact allowlist: YouTube, Vimeo, and Dailymotion public page hosts.
- Rejects credentials, non-default ports, IP-literal hosts, unsupported hosts, fragments, malformed or oversized URLs, whitespace/control characters.
- Resolves DNS and rejects any non-global address; DNS failure and empty answer fail closed.
- Rejects literal fragment delimiters, repeated trailing dots, and invalid host syntax; normalizes a single DNS root dot.
- Test coverage includes private IPv6 and mixed public IPv4/private IPv6 DNS answers.
- The platform `getaddrinfo` resolver has no application-enforced hard timeout; it may block.
- Added deterministic tests with injected DNS resolver, including private and mixed public/private answers.
- Important security decision: this is only an entry-URL gate. It does not validate yt-dlp redirects, extractor requests, manifests, CDN URLs, or media segments, and it does not prevent DNS rebinding between validation and connection.
- Therefore yt-dlp remains optional but unused. Do not wire network download into the CLI until a transport-level egress boundary has been implemented and tested for every outbound request.
- Latest verified Phase 2 CI is green: commit `a3a35df293faed2585194a2012148eca33c99b4a`, run `47694237123`, 42 tests passed and Ruff passed.


## Network transport design finding — 2026-12-06

- Reviewed yt-dlp's official networking tests and network options.
- Important finding: configuring yt-dlp with a proxy is not an enforced network boundary. Its tests explicitly exercise per-request proxy disablement (`proxies={'http': None}`) and no-proxy exclusions; the CLI documentation also permits an empty proxy value for direct connections.
- ADR-008 records the resulting architecture: isolate the downloader at OS/container network level, allow egress only to a dedicated gateway, and have that gateway validate and pin every destination IP.
- The gateway must cover redirects, extractor-generated requests, manifests, CDN endpoints, and media segments. Unknown hosts fail closed.
- This is a design decision, not an implemented control. URL downloading remains disabled. Do not mark Phase 2 complete until the gateway and bypass/redirect/DNS-rebinding integration tests pass.


## Threat model — 2026-12-06

- Added `docs/THREAT_MODEL.md` covering assets, actors, trust boundaries, local media processing, future network acquisition, prompt injection, resource exhaustion, privacy, and verification gates.
- This is an initial working threat model, not an independent security audit.
- The downloader release gates explicitly require OS/container-level egress isolation because yt-dlp proxy settings can be overridden per request and no-proxy rules can bypass a configured proxy.


## Local media network-boundary hardening — 2026-12-06

- Reviewed FFmpeg's official protocol documentation. FFmpeg supports a `protocol_whitelist` input option; all protocols are allowed by default unless restricted.
- Identified that a local playlist/manifest (for example HLS) could otherwise cause FFprobe/FFmpeg to fetch remote segment URLs, contradicting the local-only security claim.
- Added `file,pipe` input protocol restrictions to both FFprobe and FFmpeg, limited FFprobe output fields, and changed frame extraction to use one total time budget shared by probe and extraction.
- Failed extraction now removes only the application-created run directory.
- Added an integration test with a loopback HTTP server and a local HLS manifest; the server must receive zero requests.
- Verified on commit `2d1ee08570803de05debfb22a66dfc9680c66f96`: 45 tests passed; Ruff passed in both push and PR CI.
- A first attempt failed because the timestamp regex was accidentally double-escaped; the CI failure exposed it, and the next commit restored the correct regex. The verified build now exercises timestamp extraction in both unit and synthetic-media integration tests.


- Tightened the local FFmpeg input protocol allowlist from `file,pipe` to `file`; the CLI only accepts filesystem paths and does not need pipe input. The filesystem sandbox remains a separate required control because local file references are still possible.
- Final protocol-only change verified on commit `4322d62`; push and PR CI both passed with 45 tests and Ruff.


## Independent audit — 2026-12-06

- Verified the exact PR head and branch head are both `f210ae0e6a5687fabbbf30d4fe6348f6cc0c1012`; `main` remains at `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- PR #1 is open, draft, unmerged, and has no submitted reviews or review comments. It contains 82 commits and changes 20 files (1,426 additions, 1 deletion).
- The latest push and PR CI runs both pass: 45 tests and Ruff. CI currently runs pytest and Ruff only; it does not run type checking, coverage thresholds, dependency vulnerability scanning, SAST, a hostile-media corpus, or OS sandbox tests.
- The source URL policy is a standalone preflight module. It is not wired into a CLI command and cannot download URLs.
- The local FFmpeg protocol allowlist is `file`, not `file,pipe`. `file` blocks network protocols but does not sandbox local filesystem access.
- Audit found a stale `file,pipe` statement in the Phase 2 checklist and an outdated "latest verified CI" header; both are corrected in this change.
- Audit identified missing hard ceilings for input file bytes, decoded pixel dimensions, aggregate extracted-frame bytes, and FFprobe stdout capture. These remain open resource-exhaustion risks.
- Added a regression test that verifies failed frame extraction removes only its run-specific directory and preserves a user file in the selected output directory. Verified in the final 46-test CI run.
- Final audit-test verification: commit `859de84222f76131f9018e62c98bbc60c3cd6f8a`, push run `47708932763`, PR run `47708941619`; both completed successfully with 46 tests and Ruff.
- This audit is a focused code/configuration review, not a formal penetration test or independent third-party security certification.


## Resource-ceiling hardening — 2026-12-06

- Added a 2 GiB local input-file admission ceiling checked before FFprobe starts.
- Added validation for positive video dimensions and a maximum of 33,177,600 pixels per frame (up to 7680×4320).
- Added regression tests for oversized input, invalid/oversized dimensions, and the accepted pixel boundary.
- These checks do not constitute OS/container isolation. Aggregate frame-output bytes and FFprobe stdout capture remain unbounded; do not describe resource exhaustion as fully mitigated.
- URL downloading remains disabled pending the isolated worker and enforced egress gateway.
- Follow-up stream-selection review found that checking only the first FFprobe video stream could miss a larger secondary stream selected by FFmpeg. Updated admission checks to validate every video stream and fail closed on missing/invalid dimensions; added a regression test for an oversized secondary stream.


## Latest verified checkpoint — 2026-12-07 00:22 UTC

- Latest branch head `cf9b291d707ebb6c25af1c9c1eb8512b013a0d13` contains the bounded FFprobe output implementation, its tests, and import formatting correction. Latest code-bearing commit is `53dfb98822f0d94850555eda9e00caf972215c39`.
- Push CI run `47721819880` and PR CI run `47721827054` both completed successfully: 61 passed; Ruff reported all checks passed.
- The first CI attempt for the FFprobe cap failed because legacy probe tests still mocked `subprocess.run` rather than the new bounded runner. Updated those mocks; the next run passed all 61 tests but Ruff flagged import formatting, which was corrected. No `noqa` suppression was added.
- PR #1 remains open and Draft; it is not merged. PR snapshot: 99 commits, 20 changed files, 2,024 additions, 1 deletion. `main` remains unchanged at `3c2f54e`.
- Implemented local resource ceilings: input file 2 GiB; per-video-stream frame size 33,177,600 pixels; extracted frame output 512 MiB; FFmpeg stderr 8 MiB; FFprobe stdout 4 MiB and stderr 1 MiB.
- Remaining local-media risk: FFmpeg/FFprobe still lack OS/container filesystem, CPU, memory, process, and network isolation. Network downloading remains disabled.


## Documentation consistency correction — 2026-12-06

- Updated the security residual-risk text and threat-model table to reflect the implemented 2 GiB input-file ceiling and the 33,177,600-pixel ceiling applied to every video stream.
- Aggregate extracted-frame output bytes and FFprobe stdout capture remain unbounded and are still open risks.


## URL parser review correction — 2026-12-06

- Full PR review found that the URL intake policy rejected leading/trailing whitespace and control characters but did not reject an ordinary space embedded inside a URL.
- Updated validation to reject all Unicode whitespace plus control characters anywhere in the URL; added regression cases for embedded space and tab.
- Percent-encoded URL data remains distinct from literal whitespace and is not rejected by this check.


## FFprobe metadata-shape hardening — 2026-12-06

- Full review identified that unexpected JSON shapes from FFprobe could raise uncaught attribute errors instead of a typed media error.
- Added fail-closed validation for the top-level payload, stream list/elements, and format object, with regression cases for malformed structures.


## Full PR review follow-up — 2026-12-06

- Reviewed all 20 files in the current PR diff, including the CLI, media processing, caption parser, URL policy, tests, CI workflow, and security documentation.
- Fixed two additional fail-closed gaps: literal whitespace embedded inside source URLs is now rejected, and malformed FFprobe JSON object/array shapes now produce typed errors rather than uncaught attribute errors.
- The latest 57-test CI result covers both fixes. The PR remains Draft and unmerged pending the remaining filesystem/resource sandbox work and a separate explicit merge decision.


## Resource-output hardening — 2026-12-06

- Current code includes a 512 MiB cap on aggregate extracted-frame output and an 8 MiB cap on FFmpeg stderr. These controls existed in the code before this checkpoint but were missing from the older progress log and threat-model residual-risk text.
- Added bounded FFprobe subprocess capture: stdout metadata is capped at 4 MiB and stderr at 1 MiB, with process termination and typed failure when either ceiling is exceeded.
- Added regression tests for FFprobe stdout and stderr limit enforcement.
- Updated the security baseline, threat model, and phase checklist to match implemented output ceilings.
- Remaining major local-media security gap: FFmpeg/FFprobe still run without OS/container filesystem, CPU, memory, and process isolation. This is the next focus. URL downloading remains disabled.


## Stream interruption recovery — 2026-12-07

- On resume, read the complete Black Box and verified live GitHub state rather than relying on stale remembered values.
- Found that the checkpoint at 23:40 UTC did not record later commits and incorrectly described frame-output and FFprobe output caps as missing. Current code already enforced a 512 MiB frame-output cap and 8 MiB FFmpeg stderr cap; the log and threat model were corrected.
- Added hard-bounded FFprobe subprocess capture: 4 MiB stdout and 1 MiB stderr, with process termination on limit breach and typed errors.
- Added tests for both FFprobe output limits; final verified CI is 61 passed and Ruff PASS on push and PR.
- CI debugging sequence: 53dfb98 failed because the old tests patched subprocess.run after the implementation moved to _run_ffprobe_bounded; corrected in 37e1b88. That commit passed 61 tests but Ruff rejected the long import statement; formatted in cf9b291, where both CI workflows passed.
- Current branch head: cf9b291d707ebb6c25af1c9c1eb8512b013a0d13. Current PR #1 remains Draft/open and unmerged. main remains 3c2f54ed1ed699ae381f00bee41d1e45a7c4222f.
- Next work item: implement and test an OS/container media worker with explicit CPU, memory, process, filesystem, and network restrictions. Do not silently fall back to host execution if the sandbox runtime is unavailable. Keep URL download disabled until the separate egress gateway is implemented and reviewed.


## Sandbox recovery checkpoint — 2026-12-07 00:31 UTC

- Re-read the handoff log after the conversation stream was interrupted, then re-queried the live branch, PR, Actions runs, and Gmail notifications. The latest branch head at the start of this work was `f6fdd1ec68c72f3be2f4187b8507883e76f33706`; PR #1 was open/Draft/unmerged, and `main` remained at `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- The current push run `47722062009` and PR run `47722066869` both completed successfully. The PR job log explicitly confirms 61 passed in 1.07s and Ruff: all checks passed.
- The prior log contained stale statements saying aggregate frame output and FFprobe stdout were unbounded. Current implementation already caps frame output at 512 MiB, FFmpeg stderr at 8 MiB, FFprobe stdout at 4 MiB, and FFprobe stderr at 1 MiB. Security documentation is being reconciled to the implementation.
- Next focus is the local FFmpeg/FFprobe OS/container worker. A new design baseline is being recorded before implementation: OCI runtime, immutable image digest, no network, read-only root, non-root UID, dropped capabilities, no-new-privileges, bounded CPU/memory/PIDs/files/tmp, exact read-only input mount, exact per-run writable output mount, bounded logs, hard timeout, and fail-closed behavior.
- No worker code or sandbox image is implemented at this checkpoint. The current CLI still launches media tools on the host; do not describe the project as sandboxed. No host-execution fallback is acceptable once the sandbox adapter becomes mandatory.
- URL downloading remains disabled. The local worker must have no network; the downloader and its egress gateway are separate future components governed by ADR-007/008.
- The user said they will provide an additional screenshot tomorrow; continue from repository state without blocking on it unless it contains new requirements.


## Local sandbox design checkpoint — 2026-12-07 00:35 UTC

- Added `docs/MEDIA_SANDBOX.md` and ADR-009 defining a fail-closed local OCI worker for FFmpeg/FFprobe. Updated `docs/ARCHITECTURE.md`, `docs/SECURITY.md`, and `docs/PHASES.md`; corrected the stale resource-ceiling statements and the sandbox checklist formatting.
- Design requirements: immutable image digest; no network; read-only root; fixed non-root UID/GID; all capabilities dropped; no-new-privileges; seccomp/MAC; CPU, memory, swap, PID, file and tmpfs ceilings; exact read-only input mount; exact per-run writable output mount; bounded output capture; hard deadline; reliable container termination; fail-closed if any control is unavailable; no host-process fallback.
- The worker design explicitly distinguishes the isolated namespace's own loopback from host loopback services. It is not the future downloader worker and must not contain yt-dlp or network egress.
- Verification after the documentation corrections: push run `47723274701` and PR run `47723276982` both succeeded on `21006843c609b7fedacd64004996b24d28df98d4`; push job log confirms 61 passed in 1.04s and Ruff PASS.
- Current PR #1: open, Draft, unmerged, mergeable; 103 commits, 21 changed files, 2,158 additions, 1 deletion. Base/main remains `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- No new Gmail alert was found for the current documentation commits; the returned failure notifications refer to older intermediate commits.
- Sandbox implementation is not complete: no image has been selected/pinned, no runtime adapter exists, and the CLI still invokes FFmpeg/FFprobe on the host. The next implementation gate is to select a maintained base image by digest, build/scan the worker image, then implement and test the OCI adapter. Never claim isolation before real-runtime integration tests pass.
- The user plans to provide an additional screenshot tomorrow. Continue from this checkpoint; use the screenshot only if it adds requirements or identifies a concrete issue.


## Worker image research checkpoint — 2026-12-07 00:38 UTC

- Continued the sandbox design review against current official Docker and Debian documentation.
- Rootless Docker is preferred where practical because the daemon and containers run in a user namespace. Important compatibility caveat: Docker documents that rootless cgroup resource enforcement requires cgroup v2 with systemd, and AppArmor is unsupported in rootless mode. The runtime adapter must preflight actual enforcement and must not silently downgrade the security profile.
- Debian Trixie is the worker-image candidate, not yet a locked choice. Debian lists FFmpeg `7:7.1.6-0+deb13u1` in stable-security as of 2026-12-05; the Debian security tracker reports CVE-2026-144456 fixed in 7.1.6 while the Bookworm package line remains vulnerable. Do not base the worker on Bookworm/FFmpeg 5.1.x.
- No base image digest has been accepted. Public image metadata/search results were stale or inconsistent when opened, so do not copy a digest from a search snippet. Resolve the live OCI manifest in the build pipeline, verify architecture and digest, and pin a dated Debian package snapshot plus the exact FFmpeg/dependency set.
- Latest research commit at this checkpoint: `89e18d3c12c6ec98549ec343da6b4a6e7432e961`. Its push CI run `47723568869` passed 61 tests in 1.34s and Ruff. PR CI run `47723575713` was still running when this entry was written; do not claim the pair is green until it completes.
- PR #1 remains open, Draft, unmerged; API snapshot: 107 commits, 21 changed files, 2,199 additions, 1 deletion. Base/main remains `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- Gmail search for the current research commit found no new GitHub notification. Previously returned failure notifications belong to older intermediate commits.
- Next: verify the current OCI base digest from the registry in CI; build a minimal Trixie worker with the security-fixed FFmpeg package and a reproducible package snapshot; scan and record the final image digest; then implement the fail-closed OCI runtime adapter and real integration tests. No host fallback, no network in the local worker, and no yt-dlp until the separate egress gateway is proven.
- The user plans to send an additional screenshot tomorrow; it is not required to preserve or resume the current repository work.


## Third-party reuse and mobile-first direction — 2026-12-07

The user approved an audit and selective reuse of six repositories. The detailed file-level findings, license constraints, selected defensive skills, mobile-first product direction, and release gates are recorded in `docs/REUSE_AUDIT.md`.

- Adopt the CC0 harness checklist concepts and selectively distill Apache-2.0 defensive skills (container hardening, indirect prompt injection, privacy assessment), preserving all required notices.
- Use MIT Diagram Design selectively for internal architecture/security diagrams.
- Do not embed Agent Memory MCP source: it is GPL-3.0 and requires a separate compatibility/distribution decision. It is not suitable as a required iPhone-side runtime.
- Defer Browser Use runtime/cloud use; consider only local QA without paid credits or user-data transfer.
- Scientific Agent Skills are research references only; the inspected image-generation skill requires an OpenRouter API key and paid API calls, so it is excluded from the default product.
- New product requirement: phone-first PWA for users without computers. Video processing runs in an isolated backend worker; phone is a thin client. Uploads are explicit, resumable, private, bounded, and deletable. No hidden cloud transfer or paid provider calls.
- No production backend, PWA, upload API, queue, storage, public hosting, or mobile UI has been implemented by this documentation checkpoint.
- No project-wide license has been selected. Do not copy third-party files into the product without recording exact source commit, path, license, required notices, and modifications.
- This audit is documentation/design only. No packages installed, no remote scripts run, no paid services enabled, no credentials transferred, and no user media uploaded.

Current GitHub verification at 2026-12-07 08:52 UTC:
- `bootstrap/v1` head: `0f5aeb910f6114d396b1c2df004a1f70bac5d26e`.
- `main` head: `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f` (unchanged).
- PR #1 remains open, Draft, unmerged; head matches `bootstrap/v1`.
- Push CI run `47723698019` and PR CI run `47723702303` for `0f5aeb9` both completed successfully. Push job steps for tests and lint passed.
- Gmail search for an exact notification about `0f5aeb9` returned no matching thread. Broader Gmail results contained failed runs for older historical commits; do not attribute those failures to the current head.


## Vendored guidance files — 2026-12-07

- Added four verbatim Apache-2.0 defensive Agent Skills under `.agents/skills/` for container hardening, image hardening, indirect prompt injection, and privacy impact assessment. The upstream Apache license is included in `.agents/skills/THIRD_PARTY_APACHE-2.0_LICENSE`.
- Added the unchanged CC0 1.0 Harness Review Checklist under `docs/third_party/awesome-harness-engineering/` with its license.
- Added `.agents/skills/README.md` with provenance and guardrails. Skills are untrusted guidance, not executable authority; commands and claims must be checked against ORION's requirements. No upstream scripts were run.
- Source commits are pinned in `docs/REUSE_AUDIT.md`. No GPL Agent Memory source, paid Browser Use cloud feature, OpenRouter image-generation skill, or offensive SSRF exploit skill was added.
- This remains documentation and agent-guidance work. No product runtime behavior changed.


## Recovery and CI verification — 2026-12-07 09:12 UTC

The user reported a stream interruption and asked to audit and resume. Re-checked live GitHub and Gmail state.

- Branch `bootstrap/v1` head is `b378fc23ef4226c2a115556dd70e2a67cbb733c7`.
- `main` remains `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`.
- PR #1 remains open, Draft, unmerged, and GitHub reports mergeable=true / mergeable_state=clean.
- Push CI run `47786956082` and PR CI run `47786966136` both completed successfully on `b378fc2`; job steps show FFmpeg install, project/dev install, tests, and Ruff all passed.
- Gmail contains failed-run notifications for older commits `37e1b88` and `53dfb98` (runs around 00:19–00:21 UTC). These are historical intermediate failures, not failures for `b378fc2`.
- Verified that the audit, black box, four copied defensive skills, skills README, and CC0 checklist exist on the current branch.
- Corrected the skills README to state that one central Apache license file covers the copied skill files; it is not duplicated in each skill folder.
- Targeted manual spot-check found generic sudo/package-install examples in skills. No scripts or commands were run; no complete automated supply-chain scan has been performed.
- No production PWA, backend API, upload service, queue, storage, OCI worker, or public deployment exists yet. The local CLI still runs FFmpeg/FFprobe on the host.
- Next work: add explicit root-level agent operating rules and a testable mobile-first product specification, then move to the real fail-closed OCI worker implementation. Do not enable URL downloads or paid/cloud services.



## Mobile and agent harness specification checkpoint — 2026-12-07 09:14 UTC

- Added root `AGENTS.md` with source-of-truth documents, hard security boundaries, mobile-first acceptance criteria, verification workflow, third-party skill restrictions, and role split.
- Added `docs/MOBILE_PRODUCT_SPEC.md` defining the phone-only journey, resumable uploads, private quarantine, worker boundary, privacy, quotas, deletion, and mobile-beta release gates.
- Updated README to make mobile-first direction visible while explicitly stating the PWA/backend are not implemented.
- Corrected `.agents/skills/README.md`: the upstream Apache license is included once centrally, not duplicated in each skill folder.
- Latest verified code/documentation baseline before these docs-only changes: commit `b378fc23ef4226c2a115556dd70e2a67cbb733c7`, push CI `47786956082` and PR CI `47786966136` both PASS (tests + Ruff).
- New documentation commit will trigger CI. `main` remains unchanged and PR #1 remains Draft/unmerged.
- Next engineering work is the fail-closed OCI worker adapter. Do not claim sandboxing until a real pinned image and integration tests prove isolation. The phone-first PWA depends on the worker/API/storage security foundations; it is not yet a running app.


## Evaluation protocol checkpoint — 2026-12-07

- Added `docs/VIDEO_EVALUATION_PROTOCOL.md`, applying reproducible experimental-design and bounded-EDA principles without importing unnecessary scientific package dependencies.
- The protocol defines a versioned media corpus, held-out tests, frame timestamp metrics, evidence traceability, security/privacy gates, and mobile upload usability metrics.
- It explicitly distinguishes the existing synthetic smoke tests from a representative benchmark; no broad accuracy claim is made.
- Scientific Agent Skills review: experimental-design and EDA content is relevant as methodology, but the inspected experimental-design skill requires a separate Python 3.12+/NumPy/pandas/pydoe environment; the EDA skill's scripts and references form a larger bundle. No unnecessary dependency or incomplete skill bundle was copied. The current protocol captures the useful evaluation principles in project-native documentation.
- Diagram Design remains an optional reference. Its full skill expects a large linked reference/assets bundle and a style-guide onboarding gate; it was not copied partially because that would create a broken/incomplete installation. Use native Mermaid for simple architecture diagrams until a complete selective bundle is justified.


## Source provenance closure — 2026-12-07

- Recorded exact GitHub branch revisions for all six user-supplied repositories in `docs/REUSE_AUDIT.md`.
- The copied harness checklist remains pinned to the earlier exact commit `d1d59d67a42800619cf8fdd0e6d7ec84298e9e5b`; the later branch head is recorded only as a review snapshot.
- No new third-party code or dependencies were added in this checkpoint.


## Third-party skill command safety pass — 2026-12-07

- Ran a keyword-based review over all four vendored skill files for network commands, package installs, Docker/Podman launches, host namespace flags, socket mounts, secrets, and telemetry.
- Found upstream audit/scanner examples that use host network/PID namespaces and Docker socket mounts, plus optional package/model installation instructions. These examples were not executed and must not be used as ORION worker commands.
- Updated `.agents/skills/README.md` to call out those dangerous-to-copy examples. ORION's no-network, no-host-socket, no-host-namespace worker requirements take precedence.
- This is a targeted static keyword review, not a full semantic malware scan or supply-chain certification.


## Recovery audit and mobile API contract — 2026-12-07 09:17 UTC

- Re-audited the live branch after the reported stream interruption. The branch had advanced beyond the previous handoff through five documentation commits: agent operating rules, mobile beta specification, evaluation protocol, source revision manifest, and third-party skill command safety pass.
- Current branch head at audit start: `5f898d232a9401ab7aad5e7e9761d170078bc6f9`. Main remains `3c2f54ed1ed699ae381f00bee41d1e45a7c4222f`; PR #1 remains open, Draft, unmerged, and mergeable.
- Push CI run `47788154108` and PR CI run `47788162530` both PASS. Retrieved push logs confirm **61 tests passed in 1.17s** and Ruff reports all checks passed. FFmpeg install and project/dev installation steps also completed.
- Gmail search returned four failure notifications for older commits `37e1b88` and `53dfb98`; none referred to current head `5f898d2`. Do not attribute those historical failures to current CI.
- Reviewed the complete mobile product specification, agent operating rules, evaluation protocol, sandbox specification, and current local CLI boundaries. No PWA, backend API, authentication, upload service, private object storage, queue, OCI worker, or public deployment exists. FFmpeg/FFprobe still execute on the host.
- Added `docs/MOBILE_API_CONTRACT.md`: provider-neutral API design for authenticated upload sessions, bounded resumable chunks, integrity checks, private quarantine, idempotent job creation, owner-checked status/results/artifacts, cancellation, deletion, and mobile recovery tests. This is a design artifact only; no API code or service has been deployed.
- Updated Phase 4, architecture, and README to link the contract and distinguish planned design from implemented capability.
- Third-party skill audit remains targeted static/manual review, not a complete malware/supply-chain scan. Dangerous upstream examples using host namespaces/runtime sockets and optional package/model installation are explicitly prohibited for ORION worker use.
- No paid infrastructure/API, production deployment, package install, remote script, credential transfer, or user-media upload was performed.
- Next engineering gate remains the fail-closed OCI media worker: resolve and pin a verified immutable base image digest, pin Trixie package snapshot/FFmpeg version, build and scan a minimal image, produce SBOM, implement runtime adapter, and prove no-network/filesystem/resource isolation in real integration tests. Only after that should the mobile API/backend be implemented against the contract. Do not merge PR #1 without separate authorization.


## Native iOS build checkpoint — 2026-12-08

- Created isolated branch `build/ios-testflight-readiness` from `bootstrap/v1` at `a2f6a72636c63eb71bad01be09e4f8a5cdd28e2d`.
- Added macOS GitHub Actions workflow to run Swift package tests and build an unsigned iOS Simulator app. Exact workflow commit `23ef55f243341eb52d624b603c3843de8e5ef9f0`: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48029162253 completed successfully, including Swift tests and unsigned simulator build. This is not a signed build, TestFlight upload, simulator interaction, or device test.
- Owner states they do not have Apple Developer Program membership, so TestFlight distribution is blocked until account membership and signing/access are configured. Do not request or store Apple passwords or private signing material in repository.
- Follow-up change stages imported local video into a per-run private directory before analysis and removes it at the end; copying runs outside UI and forwards cancellation. Adds targeted staging tests and explicitly labels the current output OCR-only. Its own exact commit requires fresh CI and device testing; not verified by the earlier run.
- Full video understanding, transcription, report export, persistent progress, real-device tests, signing and delivery remain outstanding.


## Native private staging verification — 2026-12-08

- Exact head `f8a6fd3aa7157b33d03b0600c3b46052d8352d66`: macOS iOS workflow https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48029489370 completed successfully. Xcode 16.4; five Swift package tests passed on macOS and the unsigned simulator app built. Linux Python CI https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48029489254 passed. The file-picker flow and deletion were not exercised on a simulator or physical device; process termination may leave temporary files.
- Follow-up adds an explicitly user-invoked share sheet for a timestamped OCR-only text report and a formatter regression test. It does not transcribe, interpret scenes or automatically transmit media. Validate this follow-up on its own exact head before claiming it passes.


## Long-video sampling correction — 2026-12-08

- Source review found that 60 samples at a fixed 10-second interval cover only the first ten minutes even when a longer file is accepted. That could silently omit most of a long video.
- The follow-up spreads the same 60-frame upper bound across the full duration for videos longer than ten minutes, and adds a regression test for short, 20-minute and six-hour durations. It remains sparse OCR sampling, not comprehensive video understanding; transient events between sampled frames can be missed.
- Requires fresh exact-head macOS CI and real video/device validation. The preceding OCR share change likewise awaits exact-head verification.


## Simulator launch gate — 2026-12-08

- The iOS workflow now attempts to boot an available iPhone simulator, install the unsigned simulator app and launch it. This is a startup smoke, not an interactive test of media selection, report sharing or cancellation.
- Fresh exact-head CI is required to establish whether this runs successfully on the selected GitHub-hosted macOS environment. No claim is made for TestFlight or a physical iPhone.


## Simulator startup time limit — 2026-12-08

- The first simulator startup smoke for `6a78e3f69c9e91d66a53d654f832800422aad3aa` remained in progress for several minutes after the Swift tests and unsigned build passed. Its final outcome was not available at this checkpoint.
- Added a five-minute limit to the simulator launch step and log the selected simulator ID so an unresponsive simulator cannot hold the full job open for 30 minutes. This changes the workflow, not product behavior. Fresh exact-head CI is required; a timeout is not a successful simulator run.


## Offline speech implementation checkpoint — 2026-12-08

- User chose to defer TestFlight and asked to finish iOS first, then begin Android. No paid services or cloud audio transfer are authorized by that choice alone.
- Added an initial on-device-only Speech framework transcriber. The code checks on-device support, sets requiresOnDeviceRecognition, requests the system permission, segments the audio track, bounds each recognition task, maintains timestamps against the video and attempts to remove each temporary clip. Missing permission or unavailable on-device language fails with an explicit error. No remote model/provider is configured.
- Speech transcription is not yet wired into the UI at this checkpoint. The code, actual language support, cancellation, audio privacy and output quality require fresh Apple CI and real-device validation. Synthetic planning tests do not establish transcription accuracy.
- Latest earlier verified source tree: PR CI run 48030947772, synthetic merge commit 99138e7e125a6a996aa1b8114ae1464770d141d4, tree ce593faa36e5bd23160e4895caaf69c7c90beb7c, matching head 7c1a6614fecc695ec0d4ace6d26224f12abc3fdb. Seven Swift tests, unsigned simulator build and simulator startup passed. No device or end-to-end file-picker test.


## Offline speech UI integration — 2026-12-08

- Wired optional on-device transcription into the native prototype: language selection, system permission, sequential audio chunks and timestamped words in the UI and share report. Unsupported on-device language or a failure produces a warning and retains the OCR result; cancellation remains explicit. External audio/model transfer is not enabled.
- Product remains incomplete: model-based visual interpretation, reliable resumption/persistent reports, broad real-media tests, privacy cleanup under abrupt termination, and real-device acceptance are outstanding.
- The previous Apple CI run for speech core reached a successful macOS Swift test step; final runtime and this integration's exact-head build/tests require verification. A green synthetic/unit suite does not establish speech model availability or language accuracy.


## Local scene classification checkpoint — 2026-12-08

- Added Vision image-classification suggestions with scores alongside OCR for each sampled frame. Classification failures are explicitly marked while OCR is retained. The UI and exported report label classifications as uncertain; score is a model output, not proof, and sparse sampling can miss events.
- This remains a local deterministic evidence layer, not a multimodal language model or a complete semantic explanation of a video. No media or image is uploaded to an external provider.
- Requires fresh exact-head Swift/app CI, actual representative images and real-device testing. No quality, supported-language or accuracy claim is made.


## Local report persistence checkpoint — 2026-12-08

- Added bounded, atomic JSON storage of the most recent derived report in the app container, with local deletion and error feedback. On iOS, the report uses complete file protection and the report directory is excluded from backup; no original video is intentionally persisted. A failed save is displayed and must not be presented as durable storage.
- The previous report remains visible during a new run and is replaced only after a new result is produced; sharing and deletion are disabled while a run is active. Tests cover a report round trip, deletion, corrupt data and the size bound.
- Device backup/exclusion, file-protection behavior, user interaction and cleanup after force termination remain unverified. Only the most recent report is retained; long-running job resumption and a full history are not implemented.


## Generated-media integration test — 2026-12-08

- Added an AVFoundation integration test that creates a synthetic H.264 video, inspects it through MediaEngine, checks three frame timestamps, and confirms audio extraction rejects a video with no audio track.
- This exercises real media creation/decoding in the macOS test environment, without user footage. It does not test speech recognition, real-world codecs, memory/thermal limits, an iPhone or full semantic video interpretation.
- The new test and all recent persistence/speech/image changes require latest-head CI and device validation.


## Actual frame-timestamp defect — 2026-12-08

- The new synthetic-video integration test failed on exact head `ca04b252a8d27163d0a4c67426cbea8f5920bb2d`, run https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48034086397. Requests at 1 and 2 seconds both returned actual timestamp 0. The remaining macOS Swift tests passed.
- Root cause in the reviewed code: AVAssetImageGenerator used default, unconstrained time tolerances, so it could choose an earlier keyframe. The fix requests zero time tolerance on either side while continuing to record actualTime. This may require more decoding and its performance must be measured on actual devices.
- The integration test remains unchanged and is expected to validate the correction. Fresh exact-head CI is required; do not describe the fix as verified before that run.
- Also corrected the report UI so it distinguishes a report saved to local storage from an unsaved in-memory result if persistence fails.


## Frame repair verified and startup cleanup — 2026-12-08

- Exact head `e150c753c4e5a68a74234de5234bc3be78ad9ca3`: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48034438429 succeeded; 14 Swift tests passed, including generated H.264 media with timestamp assertions; unsigned iOS Simulator build and simulator launch passed. Python CI push also passed. This does not verify speech accuracy or iPhone execution.
- After stream interruption, resumed from that head. Added one-time startup cleanup for directories under the app temporary directory named `orion-` plus a valid UUID. It skips unrelated paths and symbolic links. Cleanup errors are shown, and temporary working directories request complete iOS file protection. The UI also reports cleanup errors at the end of a run.
- Added a regression test with abandoned and unrelated directories and a symlink. Exact-head tests and real-device file-protection / interruption behavior are pending. It is not a guarantee of deletion from storage hardware or backups.


## Recovery, documentation and readable transcript — 2026-12-08

- Resumed after an interrupted stream. At the start, exact head `e150c753c4e5a68a74234de5234bc3be78ad9ca3` had a successful push iOS workflow with 14 Swift tests, generated H.264 timestamp regression, unsigned simulator build and simulator startup.
- Added one-time cleanup of orphaned app-created temporary directories and iOS file-protection settings on follow-up head `934bb6b85b083c519b7f2052fd4bf08a7f2e391b`. Its Swift tests reached success; complete exact-head CI must be checked separately.
- Updated outdated README, iOS status, agent mission and historical PWA spec to reflect the owner's local-first native iOS direction and the later Android request. The legacy Python CLI and isolated-backend restrictions remain in force; no new paid service or cloud transfer is enabled.
- Added bounded transcript phrase grouping to improve readability while retaining word-level timestamps in the persisted data. Tests cover a pause and word preservation. Exact-head tests and real-device speech quality remain pending.


## Synthetic audio export coverage — 2026-12-08

- Refactored the on-device speech audio-chunk exporter into a testable unit without changing the network policy. It refuses to overwrite an existing destination and attempts to remove partial output after errors or cancellation.
- Added an AVFoundation test that creates a synthetic two-second silent CAF, exports a one-second M4A interval, checks its duration, and verifies that an existing destination is not overwritten. It tests audio export, not actual speech recognition or accuracy.
- Latest prior iOS CI for `03bb550fd9117c282efd4603e043e6a80085be7b` had passed the Swift test step and simulator build, but simulator launch was still pending when this note was written. Validate the follow-up on its own head.


## Actual processing progress — 2026-12-08

- Added progress reporting after each successfully processed video frame and each successfully completed audio-recognition chunk. The UI distinguishes initial copying, image analysis, speech preparation and audio chunks. It does not claim progress through a clip that has not completed.
- Extended the synthetic-video integration test to verify that frame progress is reported in order and only after each frame is consumed. Latest-head compilation, tests and device behavior remain to be checked.
- Previous source tree for `03bb550fd9117c282efd4603e043e6a80085be7b` passed PR CI: 17 Swift tests, unsigned simulator build and simulator startup, run 48036630567 (synthetic merge tree identical to the branch tree). It did not establish speech accuracy.


## iOS interface smoke test checkpoint — 2026-12-08

- Added a native XCUITest target to check that the main screen opens and that the user can toggle offline speech recognition. The simulator workflow now invokes the test after installing and launching the app; the Swift test step has a bounded timeout.
- This does not test real media selection, speech recognition, image quality or iPhone hardware. Test and build success must be established on the exact new head; the test may reveal environment or UI defects.


## Synthetic media to report — 2026-12-08

- Extended the generated H.264 integration test beyond frame decoding to run the local report path including Vision OCR and image classification on a synthetic frame, then inspect the resulting report and confirm the transcript is absent when none was requested.
- This is one deterministic, silent synthetic clip, not a complete real-world corpus or a speech/model quality test. Latest exact-head Apple CI and real-device acceptance remain necessary.


## Local media external-reference restriction — 2026-12-08

- Source review found that native iOS AVURLAsset instances were constructed using the default reference policy. Container files can reference media outside their own file; a local path alone does not prove that external references are disallowed.
- Centralized construction of local AVURLAsset instances and explicitly set AVURLAssetReferenceRestrictionsKey to AVAssetReferenceRestrictions.forbidAll for inspection, frame extraction, audio export and speech's temporary clip inspection. Non-file URLs are rejected at the helper boundary.
- Added a unit test checking the effective asset referenceRestrictions value and rejecting an HTTPS input. The generated valid H.264 integration test remains in place.
- Apple documentation: https://developer.apple.com/documentation/avfoundation/avurlassetreferencerestrictionskey and https://developer.apple.com/documentation/avfoundation/avassetreferencerestrictions/forbidall.
- This is a hardening measure, not proof that all malformed media, HLS or network access attempts are blocked. Real malicious-reference integration tests, Apple CI on this exact head, and real-device checks are required.


## Simulator UI test failure and follow-up — 2026-12-08

- PR run https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48038546420 failed on UI test `testMainScreenAndSpeechToggle`. The screen and switch existed, but tapping the switch accessibility element's default center produced the unchanged value `1`. Exact tested synthetic merge `c549e2eebdfc990947686ae2eacf691636d0c166` has the same tree as branch head `69a531fc01035ce7a9977278b1d20bf8050f473b`.
- Hypothesis, not yet proven: SwiftUI exposes the entire toggle row as one accessibility element and its center may target the label, not the actual switch. The follow-up test explicitly taps the trailing switch area, waits for a real value change, then taps again and requires the original value to return. It does not drop the interaction assertion.
- The issue remains NOT VERIFIED until the new exact-head UI test passes. Physical-device interaction remains untested.


## Browser release on AppDeploy — 2026-12-09

- Owner requested the browser edition for iOS and Android on `build/ios-testflight-readiness`. Based on `63d65d15a0b4d00c8c5f34268030f08e3aca3679`. Web sources are in `web/`. The sampling and caption parser port the existing Swift and Python implementations.
- Published on the free AppDeploy plan: https://orion-video-intelligence-tbhqs8.v2.appdeploy.ai/ (ready, snapshot `1796788301297`). Frontend-only. No uploads, hosted inference, backend or paid services. First OCR use downloads same-origin static WASM and language data. Optional local save/export includes thumbnails, imported captions and OCR results. No speech transcription or scene classification in this edition.
- Nine Node tests passed. WebKitGTK at a 390px viewport decoded a generated 192×108 H.264 movie with imported SRT; sampled times 0, 5 and 10 seconds; expected pixel changes confirmed. No local HTTP requests occurred between file selection and completed report. Checked save/reload/reopen/delete, JSON, invalid input, cancel/retry and OCR in English and Polish. The test originally found black thumbnails when video was detached; attaching it during sampling corrected measured pixels. OCR on the first complex synthetic design was inaccurate; high-contrast large lettering was recognized in both languages. These checks do not establish OCR accuracy on arbitrary videos.
- First AppDeploy validation rejected unused PostCSS plugins from its template. Removed those references and deployed. AppDeploy reported empty frontend/network error lists. Cloud Chrome opened the public URL and decoded the example: 24s, 384×216, three samples. Polish OCR visibly returned ORION VIDEO and SCENA. No physical iPhone or Android handset was available for acceptance. Tests ran locally or through AppDeploy; skip additional GitHub hosted CI for this source-and-journal push to avoid billable runner work.
