# Synthetic upload-resume comparison

2026-12-07. Not a ranking of general coding ability or a real upload test.

- Identical specification and test file: commit `6516a0ec843308f6a9f8a6a4168924c8f4691713`; test blob `f9d41d557db9484c0c4cda1473bd952c5fea707d`.
- On the same Node v24.22.3 environment, the current Wektor candidate and the Claude candidate each passed all 6 tests without changes to the test file. Claude reported Sonnet 5.5 and 6/6 in its own Node v22.23.5 run; model identity is self-reported.
- Compared by value over all 8 reachable states, with start/tick/resume/reset and one unknown event (40 transitions). Results were identical. This does not cover malformed inputs or integration behavior.
- Wektor: 20 lines / 836 bytes. Claude: 35 lines / 1034 bytes, using named constants and an explicit exhausted-input guard. The shorter candidate is already wired into the demo; replacing it is not justified by these tests.
- Claude's code was executed locally for comparison, not committed. The static demo, `main`, and the media worker were not changed. Actual iPhone Safari behavior and Fedora SELinux testing remain independent checks.
