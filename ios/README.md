# Native iOS migration checkpoint

Approved direction: local-first iPhone app. Existing Python implementation is retained as reference. This Swift package is an initial AVFoundation library, not an installable app. It implements local metadata inspection and sequential bounded-size frame extraction with actual timestamps. Inputs must be trusted app-private staged files; staging, audio, subtitles, OCR, transcription, UI, strict resource deadlines and device testing remain pending. No network service or paid dependency is introduced.

Verification: source authored through GitHub; Apple SDK compilation and tests have not been run. Run swift test on macOS with an appropriate SDK, then build and test for iOS. Do not mark the migration complete until these gates pass.
