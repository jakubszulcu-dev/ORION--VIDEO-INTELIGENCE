# ORION Video • iPhone resume micro-benchmark

Work from this brief and upload-machine.test.mjs only. Implement upload-machine.mjs as dependency-free JavaScript. No server, network, file picker, user data or real upload. Do not edit the tests. Do not implement UI for the comparison.

Exports: initialUpload(), transition(state,event). State shape: {phase,confirmed,attempts}; use plain JSON data. phase values: idle, running, paused, complete. confirmed and attempts: arrays of chunk numbers in order. Each tick while running copies one missing simulated chunk and records it as attempted and confirmed. The first run always pauses after part 3. Resume leaves 1–3 intact and sends only 4 and 5. Reset returns the initial state. Events start, tick, resume, reset. Invalid/no-op events leave the state unchanged. Never mutate the caller's state. No background timers inside the state machine.

Run node --test upload-machine.test.mjs after placing your solution beside the test. For a differently named candidate, set ORION_CANDIDATE=./candidate.mjs. Record actual test output, tool/model if visible, and whether execution was possible. Main criterion: all shared tests pass without edits. For ties, report code size and clarity rather than claiming general coding superiority. Browser and UI checks are separate.
