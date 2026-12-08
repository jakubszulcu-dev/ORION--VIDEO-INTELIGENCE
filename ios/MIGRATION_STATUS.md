# Native iOS prototype

The approved direction is a local-first iPhone app. Current code includes bounded file staging, sampled frame extraction, Vision OCR and uncertain image labels, optional on-device-only Speech recognition, one local saved report, user-initiated sharing, and startup cleanup of abandoned temporary working directories.

These capabilities remain a prototype. Language availability, transcription quality, image labels, interruption behavior, device protection and the complete workflow have not been verified on an iPhone. Sparse images and on-device labels are not full video understanding. TestFlight is deferred; no signed app has been delivered. No provider, paid API, or automatic media upload is enabled.

Verified baseline: exact head `e150c753c4e5a68a74234de5234bc3be78ad9ca3`, 14 macOS Swift tests including generated H.264 frames, unsigned simulator build and simulator startup: https://github.com/jakubszulcu-dev/ORION--VIDEO-INTELIGENCE/actions/runs/48034438429. Later code requires fresh exact-head verification.

The supported development path uses macOS/Xcode, `swift test`, XcodeGen, and an unsigned simulator build. The owner has requested an Android version after the iOS work. See the Black Box for the exact latest checkpoint.
