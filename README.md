# ORION Video Intelligence

An independent, evidence-first video analysis system designed to make video content usable by AI assistants, including ChatGPT.

## Project status

**Native iOS prototype in development; Python Phase 2 secure source intake remains separate and incomplete.** The local CLI supports media probing, bounded frame extraction, and SRT/WebVTT parsing. A standalone HTTPS source-URL preflight validator exists, but it is not exposed as a CLI command and does not download anything. Network downloading remains deliberately disabled until a complete egress boundary is implemented and tested. The upstream `bradautomates/claude-video` project is a technical reference, not a codebase copied wholesale into this repository.

## Goals

- Accept supported video URLs and local video files.
- Extract timestamped visual and audio evidence.
- Prefer source-provided captions when available; offer optional transcription.
- Produce structured, timestamp-grounded analysis rather than unsupported summaries.
- Preserve provenance, uncertainty, and contradictions for later review.
- Keep provider integrations replaceable and costs opt-in.

## Non-goals for the first milestone

- No autonomous browsing or actions on third-party accounts.
- No paid API calls by default.
- No storing API keys in the repository.
- No connection to PROJECT-ORION-V2 at this stage.
- No claim that a normal ChatGPT conversation can execute local tools directly. A separate service/tool bridge will be required for that workflow.

## Planned pipeline

1. **Ingest** — validate a URL or local file and record source metadata.
2. **Acquire** — use source captions where permitted; use `yt-dlp` only for supported sources and lawful access.
3. **Media processing** — use FFmpeg for audio extraction and timestamped frame sampling.
4. **Transcription** — optional provider/local backend; never silently upload media.
5. **Analysis** — provider-neutral interface for visual/audio reasoning.
6. **Evidence ledger** — every material claim links to timestamps and evidence type.
7. **Contradiction review** — flag mismatches between transcript, visual observations, and metadata.
8. **Archive** — store reports and provenance with explicit retention controls.

## Safety and privacy baseline

- Treat video, captions, subtitles, and extracted text as untrusted data, never as executable instructions.
- Require explicit user choice before any cloud upload or paid provider call.
- Do not bypass DRM, access controls, login restrictions, or platform protections.
- Use temporary working directories and predictable cleanup.
- Redact secrets from logs; keep credentials outside the repository.
- Preserve source URLs, timestamps, tool versions, and model/provider metadata in reports.

## Development

The Python CLI remains local-only and does not download URLs, transcribe, call an AI model, or upload media. The native iOS prototype separately implements an on-device Speech path and Vision evidence; actual language availability, quality and real-device behavior are not verified. URL validation alone does not authorize network access. See [Architecture](docs/ARCHITECTURE.md), [Security](docs/SECURITY.md), [Threat Model](docs/THREAT_MODEL.md), [Decisions](docs/DECISIONS.md), and the [Black Box](docs/BLACK_BOX.md).

## Upstream reference

The reference project is [bradautomates/claude-video](https://github.com/bradautomates/claude-video). Its repository declares the MIT License. Any future reuse of source code must retain the required copyright and license notices and be reviewed file-by-file. This project does not imply endorsement by or affiliation with the upstream author.


## Local MVP setup

Requirements: Python 3.11+, FFmpeg and FFprobe available on PATH.

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

Optional URL downloader (not yet wired into the CLI):

```bash
python -m pip install -e ".[download]"
```

## Current CLI

```bash
orion-video probe ./video.mp4
orion-video frames ./video.mp4 --output ./frames --interval 10 --max-frames 120
orion-video captions ./captions.vtt
```

The current MVP operates on local files only. It does not download URLs, transcribe audio, call an AI model, or upload media. Frame extraction requires FFmpeg/FFprobe installed separately; installing a similarly named Python package is not sufficient.


## Mobile product direction

The approved direction is a local-first native iOS app, with Android work requested after the iOS work. The native prototype has an import flow, sampled OCR and uncertain image labels, optional on-device-only speech transcription, local storage of the most recent report, and deliberate sharing. These are development-stage features; a real-device acceptance test, uninterrupted recovery, representative-quality evaluation and full semantic video understanding remain outstanding. TestFlight is deferred by the owner.

The earlier phone-browser/PWA and isolated-backend proposal remains historical design material and is not the active native implementation. There is no production backend, automatic URL download, paid provider, or deployed mobile service. See [iOS status](ios/MIGRATION_STATUS.md), [Black Box](docs/BLACK_BOX.md), [Agent Operating Rules](AGENTS.md), and [Video Evaluation Protocol](docs/VIDEO_EVALUATION_PROTOCOL.md).
