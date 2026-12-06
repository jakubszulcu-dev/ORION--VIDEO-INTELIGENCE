# Architecture Decision Record

## ADR-001 — Independent repository

**Status:** Accepted

Build ORION Video Intelligence as an independent project. Do not couple it to PROJECT-ORION-V2 until the video system has a tested, stable interface and the user explicitly approves integration.

## ADR-002 — Evidence-first outputs

**Status:** Accepted

Material findings must cite timestamps and evidence type. Separate direct observation, transcript content, inference, and uncertainty. A transcript alone cannot prove what is visually present.

## ADR-003 — No paid provider by default

**Status:** Accepted

The first implementation path must be usable without paid API credentials. Cloud providers are optional adapters and require explicit selection and cost awareness.

## ADR-004 — Provider-neutral architecture

**Status:** Accepted

Avoid binding the core pipeline to a single model vendor. The initial target is ChatGPT-compatible workflows, but the service boundary must allow alternative providers.

## ADR-005 — Upstream reuse is license-aware

**Status:** Accepted

The reference repository bradautomates/claude-video declares MIT. Reuse is legally possible subject to retaining copyright and license notices. Prefer independently designed interfaces and selective, reviewed reuse over blind copying.

## ADR-006 — Phase-gated implementation

**Status:** Accepted

Start with documentation and threat boundaries. Add ingestion, media processing, transcription, analysis, and integrations in separately testable phases. No live external actions or hidden uploads.
