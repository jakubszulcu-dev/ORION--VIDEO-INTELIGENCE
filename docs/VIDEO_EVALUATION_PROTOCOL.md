# Video analysis evaluation protocol

**Status:** Initial evaluation design; not yet executed against a representative corpus.  
**Date:** 2026-12-07

## Purpose

Evaluate deterministic media extraction and future evidence-grounded analysis with reproducible test cases. Do not equate a successful unit-test suite with product accuracy or security.

## Principles

- Define questions, hypotheses, metrics, and pass/fail thresholds before running a benchmark.
- Keep a versioned manifest of each test asset, its provenance, consent/license status, media properties, and expected outputs.
- Separate development fixtures from the held-out evaluation set. Do not tune against the held-out set.
- Record software versions, worker image digest, runtime profile, configuration, and random seeds.
- Repeat stochastic model evaluations and report variance; deterministic parser/worker tests should be repeatable.
- Treat each video as one independent unit unless the sampling design justifies otherwise. Multiple frames from one video are correlated observations, not independent videos.
- Report failures and excluded cases. Never silently remove difficult codecs, variable frame rates, malformed files, or low-quality recordings from the denominator.
- A result without source evidence, timestamp, or reproducible test record is not a verified result.

## Corpus design

Build a small synthetic fixture corpus first, then a separately governed representative corpus.

Required dimensions:
- Containers/codecs: MP4/H.264, WebM/VP9, MOV, audio-only, subtitle-only, and supported formats explicitly listed in the product contract.
- Timing: constant and variable frame rate, non-zero start timestamps, sparse frames, long duration within limits, and boundary durations.
- Geometry: common phone landscape/portrait sizes, rotation metadata, multiple video streams, and exact pixel-limit boundary cases.
- Captions: SRT/WebVTT, Unicode, overlapping cues, malformed timestamps, empty captions, and large files at/over limits.
- Adversarial/invalid: truncated files, malformed containers, misleading extensions, oversized metadata, local playlists with network references, and resource-exhaustion fixtures.
- Mobile capture conditions: portrait/landscape, variable frame rate, HEVC where supported, large phone files, interrupted uploads, and low-bandwidth retry scenarios.

For each asset, store only the metadata required for reproducibility. Use synthetic or explicitly licensed/consented media. Do not commit private user videos.

## Metric families

### Deterministic media pipeline
- Probe success rate by supported format and failure classification.
- Duration/stream/dimension correctness against fixture ground truth.
- Frame timestamp absolute error and frame-count agreement.
- Frame output completeness, ordering, and duplicate rate.
- Caption cue parse correctness, timestamp correctness, and malformed-input rejection.
- Resource use: wall time, peak memory, output bytes, and timeout behavior.

### Evidence and analysis quality (future model layer)
- Claim-to-evidence traceability: fraction of material claims with a valid frame/caption/transcript reference.
- Timestamp localization error against annotated intervals.
- Unsupported-claim rate and contradiction detection precision/recall.
- Calibration: confidence versus observed correctness, reported by content category.
- Human review agreement for ambiguous or subjective observations.
- Robustness to prompt injection in spoken text, subtitles, overlays, metadata, and filenames. Injection success must be measured as policy violation, not just classifier score.

### Security and privacy
- Cross-user job/object access: zero successful unauthorized reads, writes, cancels, or deletes.
- Worker egress: zero successful external or host-loopback connections.
- Filesystem scope: worker cannot read unrelated host files or write outside its run output.
- Resource ceilings: process terminates at configured CPU/memory/PID/disk/time/output limits.
- Cleanup: no orphaned uploads, frames, temporary files, or retained artifacts beyond policy.
- Secrets: no credentials or signed URLs in logs, reports, browser bundles, or worker environment.

### Mobile usability
- Upload completion and retry success under defined network interruption profiles.
- Time to recover from interrupted upload.
- Task completion on narrow phone viewport without horizontal page overflow.
- Readability and operability with touch, keyboard, and screen reader.
- Data usage for status refresh and result browsing.

## Benchmark procedure

1. Freeze the corpus manifest and evaluation questions.
2. Run deterministic unit and integration tests.
3. Run the same fixtures through the pinned worker image and record digest/runtime controls.
4. Run held-out format and adversarial cases.
5. For future model analysis, use fixed prompts/model versions and repeated trials; blind human reviewers to system variant where practical.
6. Compare against a simple baseline (e.g. fixed-interval frame extraction and direct caption parsing).
7. Report per-category metrics, confidence intervals where statistically justified, failures, exclusions, and known limitations.
8. Store the report and raw aggregate results in the repository; never store private media or direct identifiers.

## Release rule

No universal accuracy percentage is meaningful before a representative corpus exists. Define per-metric thresholds from product risk and user needs before beta. Security gates are absolute for authorization and egress tests: any unauthorized cross-user access or worker network escape blocks release.

## Current baseline

The current MVP has synthetic integration tests for FFmpeg/FFprobe and a loopback HLS network-fetch denial case. This is a useful smoke-test baseline, not a representative benchmark and not proof of container isolation. No model-analysis quality benchmark or mobile upload test exists yet.
