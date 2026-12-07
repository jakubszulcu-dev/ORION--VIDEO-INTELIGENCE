# ORION Video — prototype for iPhone

Private static demo; no backend, file picker, media transfer, or external requests after the page assets load. Synthetic progress lives in the current browser. No changes were made to main or the worker branch.

## What to try
- Start: 3 of 5 fictitious parts complete before a simulated interruption.
- Resume: only parts 4 and 5 run; a clearly marked example report appears at 5/5.
- Cancel during running or the interruption: progress is cleared, late ticks cannot restore it, and reload does not resurrect the run. Start a new independent attempt if desired.
- Reset after successful completion: no stale report is shown.

## Verification
Run `node --test upload-machine.test.mjs demo-flow.test.mjs` from this directory. The original signed-off comparison fixture was not changed; see BENCHMARK.md. The new tests cover cancellation, consistent restore, and report visibility.

All 12 automated cases passed in Node v24.22.3. Verified in cloud Chrome: stopped at 3, cancelled, reloaded and remained cancelled; a fresh run resumed to 5 and showed the report. On 2026-12-07 Jakub reported completing the requested iPhone Safari check: pause at 3/5, reload, resume. Self-reported; no device logs collected. This does not cover cancellation on a physical iPhone. These are not tests of SELinux, FFmpeg or real upload.
