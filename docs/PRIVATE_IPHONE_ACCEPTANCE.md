# ORION Video — private iPhone acceptance checkpoint

Jakub wants to test on his own iPhone in Safari, not on Acer or through a terminal.
Builds and security diagnostics can run on a controlled backend host; they do not
substitute for acceptance in Safari. The project is separate from the trading ORION.
The requested “80% ready” is a milestone, not an estimate rounded up from commits.

## Required evidence for that milestone

- [ ] **Private access.** The owner opens one private URL from Safari in a new session.
  A non-owner cannot open uploads, status, reports or artifacts and is not told
  whether another user's identifiers exist. Do not deploy the synthetic bearer fixture.
- [ ] **Real service with synthetic input.** From Safari use only an opt-in generated
  clip initially, with clear size, destination and retention. The service receives
  and verifies bytes, confirms each part durably and processes no incomplete object.
  Lose connectivity, reload and resume without resending acknowledged parts.
- [ ] **Isolated processing on the candidate build.** Verify enforcing SELinux,
  worker profile, input mount, host-loopback isolation, measured CPU/RAM/PID limits,
  controlled stdout, and removal on cancellation/timeout. Check that the isolated
  FFprobe inspects the generated media and FFmpeg returns expected timestamped frames.
  No host execution fallback, no uncontrolled writable host bind, no network in
  the worker. Proof from the pinned Debian base is not proof for the shipped image.
- [ ] **One request, one job, one evidence-backed report.** Losing the create response
  or reloading Safari keeps the same job. The phone shows meaningful queued/running/
  failed/completed states and a report tied to the generated clip, not mock data
  from the static demo. Repeat the check when the server restarts.
- [ ] **Stop and delete.** Cancel a genuinely running isolated job and independently
  confirm it stopped. Deletion revokes access immediately, and physical completion
  is reported only after storage confirms originals, partials and artifacts removed.
- [ ] **Owner acceptance on iPhone.** On the target device, complete the happy path
  and separately the resume, failure-recovery and delete paths. Record Safari/device,
  exact deployed build, what was observed and what was not. No terminal or plugins.

## Evidence already collected

- Separate static demo: Jakub reported the 3/5 pause, refresh and resume flow on
  iPhone. That check was not an actual upload or a device log.
- Private localhost fixtures implement and verify resumable SQLite upload and
  HTTP behavior over synthetic bytes. The browser test uses Node Fetch, not Safari.
- Fedora TCG readiness and two live containers on the pinned Debian base passed
  the narrow MCS marker check: read own, deny peer, remove both. The base lacked FFmpeg.
- First offline FFmpeg image attempt stopped in APT before FFmpeg could run. The
  207 archives and exact FFmpeg version were verified from Debian signed snapshots.
  The retry keeps the guest and build offline; the APT dry run only confirms path
  handling, not image build or runtime. The first corrected run succeeded in unpacking
  and configuring FFmpeg but reached its build timeout before producing an image ID;
  the longer build completed. The Fedora smoke then failed at the enforced SELinux
  label check before FFprobe or frame extraction.
- Synthetic job lifecycle work on the separate prototype branch has passed local
  tests. Its example report explicitly marks analysis as not performed. It is not
  a deployed job service.

## Keep out of this scope

No real personal films until the synthetic journey and isolation gates pass and
Jakub explicitly chooses to test real media; no public hosting, paid provider,
automated external downloads, transcription, or model-provider transfer by default.
No merge to `main` without separate approval. Checkpoints always report the exact
test boundary and real outcome; there is no percentage claim without acceptance.
