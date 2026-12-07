# ORION Video — prototype for iPhone

A static synthetic 5-part upload simulator. There is no backend, file picker, media transfer, or external request after the page assets load. State lives in the current browser. No changes were made to the production-oriented branch.

The immutable shared benchmark brief and tests are on commit 6516a0ec843308f6a9f8a6a4168924c8f4691713. The candidate exposes two pure functions with no dependencies. Run `node --test upload-machine.test.mjs` from this directory. The six cases cover idle, interruption after 3 parts, reload-compatible state, duplicate resume, reset and immutability.

The browser flow was verified in cloud Chrome: 0 → stop at 3 → reload preserves 3 → resume to 5 → reset. Real iPhone Safari verification is pending. This is not a test of SELinux, FFmpeg or real upload. Claude's separate candidate is pending.
