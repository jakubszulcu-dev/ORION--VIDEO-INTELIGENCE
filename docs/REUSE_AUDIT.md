# Third-party reuse audit and mobile-first product roadmap

**Audit date:** 2026-12-07  
**Target repository:** `jakubszulcu-dev/ORION--VIDEO-INTELIGENCE`  
**Working branch:** `bootstrap/v1`  
**Scope:** six user-selected public repositories. This is a technical and license triage, not a legal opinion or a complete security audit.

## Product direction approved by the user

ORION Video Intelligence must be usable from a phone by people who do not own a computer or cannot afford one. The intended product experience is a responsive web application / installable PWA. Users should be able to select a video from a phone, submit an analysis job, follow progress, and inspect timestamped results without installing Python, FFmpeg, a terminal, or a desktop agent.

Heavy and hostile-media processing belongs in a controlled backend worker, not on the user's phone. Mobile access does not mean silently uploading media: the user must see what will be transferred, where it is processed, retention/deletion rules, and whether a paid provider is involved before submission.

The service must be designed for low-end phones and unreliable mobile networks:
- responsive, accessible UI with large touch targets and clear language;
- resumable/chunked uploads, retry after interruption, upload progress, and explicit cancel;
- bounded file size, duration, queue depth, per-user concurrency, and processing time;
- low-bandwidth status polling or server events, compact previews, and downloadable reports;
- clear quota/cost disclosure and a usable free entry tier where infrastructure economics permit;
- no requirement for local compute, paid software, or a developer account to use the eventual product.

Hosting and video storage are not free to operate. Do not promise unlimited free processing. Start with local/self-hosted development and a cost-capped deployment design; do not activate paid infrastructure or provider APIs without a separate explicit decision.

## Repository-by-repository findings

### 1. adamrdrew/agent-memory-mcp

- URL: https://github.com/adamrdrew/agent-memory-mcp
- Repository license: GPL-3.0.
- Purpose: MCP server for persistent agent memory using LanceDB, hybrid BM25/vector search, local ONNX embeddings, and optional JSON hardcopy backup.
- Useful ideas: durable structured memories, hybrid retrieval, explicit categories, human-readable backup, and temporal relevance.
- Decision: **do not merge its source into the ORION application or copy files into this repository at this stage.** GPL-3.0 permits copying and modification, but distributing a combined/derivative covered work can impose GPL source and licensing obligations. Keep any future evaluation as a separate optional developer-side process, after deciding the product's own license and deployment model.
- Mobile suitability: it is not an on-device iPhone memory solution; the documented installation is a Node/MCP process and first setup downloads an embedding model of roughly 80 MB. Do not require this on end-user phones.
- Security review required before any evaluation: inspect MCP tool authorization, database path handling, concurrent writes, backup permissions, model download integrity, and retention/deletion semantics.

### 2. ai-boost/awesome-harness-engineering

- URL: https://github.com/ai-boost/awesome-harness-engineering
- Repository LICENSE: CC0 1.0 Universal (confirmed from the LICENSE file).
- Purpose: curated patterns, resources, and templates for reliable agent harnesses.
- Decision: **reuse/adapt relevant checklist and template ideas.** CC0 permits copying, modification, and commercial use without asking permission. Keep attribution as good practice and record the source URL.
- Selected concepts for ORION: explicit tool permissions, scoped context, durable state, error messages that support recovery, verification gates, observability, and written justification for skipped release checks.
- Do not copy the entire link collection as runtime dependencies; it is reference material, not executable infrastructure.

### 3. mukul975/Anthropic-Cybersecurity-Skills

- URL: https://github.com/mukul975/Anthropic-Cybersecurity-Skills
- Repository LICENSE: Apache-2.0. The repository itself states that it is an independent community project and is not affiliated with Anthropic.
- Decision: **selectively reuse defensive skills**, preserving Apache-2.0 notices and the relevant per-skill LICENSE files/attribution. Do not install the full collection of hundreds of skills.
- Initial candidates:
  - `skills/hardening-docker-containers-for-production/SKILL.md` — non-root, dropped capabilities, read-only root, seccomp/MAC, minimal images;
  - `skills/performing-container-image-hardening/SKILL.md` — image minimization and scanning;
  - `skills/detecting-indirect-prompt-injection/SKILL.md` — untrusted captions, transcripts, web pages, images and metadata;
  - `skills/performing-privacy-impact-assessment/SKILL.md` — data-flow, retention and privacy review.
- Important exclusion: do **not** import or run offensive exploitation skills (including SSRF exploitation) as ordinary build steps. Translate the relevant threat cases into safe, controlled regression tests against local fixtures. The existing ORION URL validator is only an input preflight; it does not replace connection-time egress enforcement.
- Do not copy example Dockerfiles blindly. Some examples use Bookworm and generic Python images; ORION's selected FFmpeg/Trixie baseline and sandbox specification take precedence. Review every command and dependency against our threat model.

### 4. K-Dense-AI/scientific-agent-skills

- URL: https://github.com/K-Dense-AI/scientific-agent-skills
- Repository LICENSE.md: MIT. Preserve the copyright and license notice for copied material; check any individual skill's frontmatter and bundled assets before reuse.
- Decision: **reference selectively, not install wholesale.** The current repository tree's direct image-generation skill requires an OpenRouter API key and paid API usage; it is not suitable for ORION's no-paid-provider default and is not a video-analysis engine.
- Potential future value: scientific method, evidence grading, reproducible experiments, source citations, and benchmark design. Select only a skill whose actual content applies to video/audio analysis, evaluation, or scientific evidence. Do not add a dependency solely because the collection is large.

### 5. browser-use/browser-use

- URL: https://github.com/browser-use/browser-use
- Repository LICENSE: MIT. Preserve the copyright and license notice if source code or substantial portions are copied.
- Purpose: browser automation and QA infrastructure; it is not a mobile UI framework and does not replace the media-processing worker.
- Decision: **defer runtime adoption; consider it for controlled browser QA only.** Prefer local, self-hosted browser automation for development tests. Do not require Browser Use Cloud, cloud browser credits, automatic account creation, or external browser sessions in the product. The upstream QA skill describes paid cloud-browser usage; this conflicts with the initial no-paid-service constraint.
- Security boundary: never give a browser agent unrestricted access to user accounts, secrets, or internal worker networks. Treat page content as untrusted. Do not use browser automation to bypass access controls.

### 6. cathrynlavery/diagram-design

- URL: https://github.com/cathrynlavery/diagram-design
- Repository LICENSE: MIT. Preserve the copyright and license notice for copied code/assets.
- The Agent Skill is separately marked MIT and produces self-contained HTML/SVG diagrams.
- Decision: **reuse the skill selectively for internal architecture and security diagrams**, not as a runtime dependency. Copy only the needed skill instructions/examples, include license notices, and avoid importing the full example gallery unless needed.

## Cross-project adoption plan

### Adopt now as design inputs
1. Adapt the CC0 harness checklist into ORION's own release/handoff checklist.
2. Distill the Apache-2.0 defensive container and indirect-prompt-injection guidance into ORION-specific review procedures. Preserve attribution and license files for any verbatim copied material.
3. Use Diagram Design for architecture, trust-boundary, upload, worker, and evidence-flow diagrams when those diagrams materially clarify decisions.

### Evaluate later
1. Evaluate Agent Memory MCP only as a separate developer-side service; do not embed GPL code until product licensing and distribution implications are decided.
2. Evaluate Browser Use only for local browser QA and only if it can run without cloud credits or transmitting private project/user data.
3. Review Scientific Agent Skills for specific evidence/research/evaluation workflows. Exclude API-key and paid-provider dependencies from the default product.

## Mobile-first target architecture (planned, not implemented)

`Phone/PWA -> authenticated API -> resumable upload -> private quarantine storage -> job queue -> isolated no-network media worker -> evidence artifacts -> result API -> phone/PWA`

- The browser is a thin client. It never runs FFmpeg and never receives worker or storage credentials.
- Upload authorization is short-lived, scoped to one object and one job, size-limited, and cannot read other users' objects.
- Uploaded media enters quarantine and is not treated as trusted until validated. The media worker receives only the exact input object, read-only, and a per-job output directory.
- The media worker has no network access. The future downloader/egress gateway remains a separate security boundary and is not implied by this design.
- Job ownership is checked on every read, cancel, retry, and delete operation. Users cannot guess another job's identifier to access its media or results.
- Retention is explicit and bounded. Users can delete uploads and derived artifacts; deletion status is observable.
- Logs contain job IDs and operational metadata, not raw media, captions, secrets, or signed upload URLs.
- Provider/model processing is opt-in and separately disclosed. Local deterministic processing remains the default.
- Costs are bounded at admission time: maximum upload size, duration, frames, CPU, memory, wall-clock time, queue length, concurrency, storage TTL, and per-account quota.
- The service must not claim end-to-end privacy or hostile-media isolation until storage, API authorization, worker isolation, deletion, and deployment controls are independently tested.

## Release gates before a public mobile service

- Authentication or a carefully rate-limited anonymous access design; per-object and per-job authorization tests.
- Private storage buckets; short-lived scoped upload/download grants; no public object URLs.
- Resumable upload and retry tests on slow/interrupted mobile connections.
- Malware/untrusted-media quarantine and fail-closed worker processing.
- Container/image scanning, SBOM, immutable image digest, and documented patch cadence.
- CPU/memory/PID/disk/output/time limits with reliable worker termination.
- Retention/deletion tests including derived frames, audio, transcripts, logs, backups, and abandoned jobs.
- Privacy notice, explicit cloud/provider consent, and clear free-tier limits.
- Mobile browser QA on narrow screens, keyboard/screen-reader accessibility, and at least one low-end device profile.
- No production release based only on a successful unit-test suite.

## Licensing and provenance rules

- The ORION repository currently has no selected project-wide license. Do not add a project-wide LICENSE or imply the product is MIT/Apache/GPL until the user chooses.
- Every copied file must retain its applicable copyright/license notice. Keep per-skill LICENSE files when supplied and maintain a third-party notices inventory.
- Record upstream repository, exact commit SHA, file path, license, local modifications, and date for every copied component.
- CC0 materials may be adapted freely; MIT and Apache-2.0 reuse must preserve required notices; GPL-3.0 code stays separate unless the user deliberately chooses compatible distribution terms.
- A repository-level license label is not a substitute for checking individual assets, fonts, datasets, model weights, scripts, and third-party dependencies.
- No remote install scripts, package installation, model download, browser session, paid API, cloud deployment, or secret transfer is authorized merely by this audit.

## Sources reviewed

- https://github.com/adamrdrew/agent-memory-mcp
- https://github.com/ai-boost/awesome-harness-engineering
- https://github.com/mukul975/Anthropic-Cybersecurity-Skills
- https://github.com/K-Dense-AI/scientific-agent-skills
- https://github.com/browser-use/browser-use
- https://github.com/cathrynlavery/diagram-design


## Actual files vendored — 2026-12-07

Copied verbatim:
- Four defensive Apache-2.0 skills under `.agents/skills/`: container hardening, image hardening, indirect prompt-injection defense, and privacy impact assessment.
- The upstream Apache-2.0 license text is included once at `.agents/skills/THIRD_PARTY_APACHE-2.0_LICENSE`, covering these copied skill files.
- The unchanged CC0 1.0 Harness Review Checklist is at `docs/third_party/awesome-harness-engineering/HARNESS_CHECKLIST.md`, with its license file adjacent.
- `.agents/skills/README.md` records provenance and safe-use limits.

Pinned source revisions:
- `mukul975/Anthropic-Cybersecurity-Skills`: `54a798831d2266a3ca61ce68a7acb80b81160d57` (Apache-2.0).
- `ai-boost/awesome-harness-engineering`: `d1d59d67a42800619cf8fdd0e6d7ec84298e9e5b` (CC0 1.0).

No offensive/SSRF exploitation skill, executable script, dependency, model, or cloud integration was copied or run. The copied documents are advisory and do not replace ORION-specific security tests. The other four repositories remain evaluation-only as described above.


## Post-vendoring safety spot-check — 2026-12-07

- Read the frontmatter and representative workflow sections of all four vendored skills and the harness checklist.
- The skills include generic setup commands (including sudo/package installation examples). No command was executed. Skills remain untrusted advisory content; any proposed command must be independently reviewed against the project's sandbox design.
- No obvious instruction to exfiltrate secrets or disable ORION's security boundary was identified in the inspected sections. This was a targeted manual spot-check, not a complete automated malware or supply-chain scan.
- Corrected provenance clarification: one upstream Apache-2.0 LICENSE text is stored centrally at `.agents/skills/THIRD_PARTY_APACHE-2.0_LICENSE`; it is not duplicated into each skill directory.


## Agent harness and mobile specification additions — 2026-12-07

- Added root `AGENTS.md` to make project guardrails, verification expectations, third-party skill trust boundaries, and mobile acceptance criteria discoverable to coding agents.
- Added `docs/MOBILE_PRODUCT_SPEC.md` as the product-level acceptance specification for phone-only use. It defines a resumable upload journey, private quarantine, per-job authorization, isolated worker processing, deletion, cost controls, and a realistic mobile beta gate.
- These are design and workflow artifacts only; no mobile UI, API, upload, storage, queue, or deployment has been implemented.


## Scientific and diagram skill selection decision — 2026-12-07

- Reviewed `experimental-design`, `exploratory-data-analysis`, and `citation-management` from K-Dense-AI. The experimental-design skill expects Python 3.12+, NumPy, pandas, and pydoe; citation-management expects external scholarly APIs and optional credentials. The EDA skill is bounded and privacy-conscious but references a broader script/reference bundle and optional dependencies. None was copied as an incomplete skill. Their relevant reproducibility, held-out evaluation, bounded inspection, and evidence-ledger principles were distilled into `docs/VIDEO_EVALUATION_PROTOCOL.md` without adding runtime dependencies or network calls.
- Reviewed the MIT Diagram Design skill. It links many required type references, style-guide files, templates, scripts, and assets and includes an onboarding gate. Copying only `SKILL.md` would leave broken references, while vendoring the full 54-type bundle would be disproportionate. It remains a reference for future diagrams; native Mermaid is sufficient for simple internal architecture diagrams now.


## Complete source revision manifest — 2026-12-07 09:16 UTC

The following branch heads were resolved from GitHub during this review. For copied content, the exact copy-time revisions above remain authoritative; for evaluation-only repositories, these are the revisions inspected during the audit.

| Repository | Reviewed revision | License | Disposition |
|---|---|---|---|
| `adamrdrew/agent-memory-mcp` | `beaa5d9b1946b31ade0178ff8dd8d9680cad6ae3` | GPL-3.0 | Not vendored; keep separate pending product-license decision |
| `ai-boost/awesome-harness-engineering` | `247a329c35218d6127df4600c54a8dbda56d2cba` | CC0-1.0 | Checklist copied from earlier pinned revision `d1d59d67a42800619cf8fdd0e6d7ec84298e9e5b` |
| `mukul975/Anthropic-Cybersecurity-Skills` | `54a798831d2266a3ca61ce68a7acb80b81160d57` | Apache-2.0 | Four defensive skills copied verbatim |
| `K-Dense-AI/scientific-agent-skills` | `4c84072e38c381581b8217a314211d24cc20a4d3` | MIT (individual skills/assets still checked) | Methodology reviewed; no incomplete skill bundle copied |
| `browser-use/browser-use` | `51b3cf3062e88fb3aec5223ef8ec6e47bf58dac9` | MIT | Evaluated; runtime deferred, local QA only if later justified |
| `cathrynlavery/diagram-design` | `bba73a8115d619bf7b48256b1bf81d5351f26463` | MIT | Evaluated; full linked bundle not copied partially |

Repository branch heads can change. Never update vendored files from a moving branch without recording the new exact commit, rechecking license notices, and reviewing the diff.


## Third-party skill command review — 2026-12-07

A repository-wide keyword pass over the four vendored SKILL.md files identified examples that must not be copied into the ORION worker:
- The upstream Docker hardening skill includes a host-audit example using host networking/PID namespaces and a read-only Docker socket mount.
- The image-hardening skill includes a Docker socket mount in a scanner example.
- The prompt-injection skill lists package/model installation commands (including large ML dependencies) and optional OCR setup.
These are upstream examples for their own contexts, not approved ORION commands. They were not executed. The skills README and root AGENTS.md now explicitly prohibit using host namespace/socket examples in the media worker or installing optional packages/models without review. ORION's own sandbox specification takes precedence.
