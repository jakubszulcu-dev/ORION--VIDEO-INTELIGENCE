# Local visual-model synthetic probe

This is an isolated feasibility experiment for the native app, not an integrated or production model.

- Inference source: ggml-org/llama.cpp commit `6e782a1e679bc9dcc1d9ea65b0f97baa97666008`. The upstream CLI describes itself as experimental. Multimodal APIs can change.
- Candidate: ggml-org/SmolVLM2-256M-Video-Instruct-GGUF, revision `a48f519adb9e5a5f262e3a5004fb9a88fcfca54e`; its model card declares Apache-2.0. Language model Q4_K_M SHA-256 `159de7db92a9f5817c05ed2527fc7ca223939e7cca06589051fc34d5dca1cffa`; image projector Q8_0 SHA-256 `05d5751132244a6ebd64cba9b34898c0d874b2cb78159d758e1d4da3aad91581`.
- Both model files together require roughly 235 MB of download before runtime. Their checksum is verified before use. Actual app disk, memory, heat, latency and battery costs are not measured.
- The workflow compiles CPU-only inference in a disposable GitHub runner and generates a synthetic red/blue image. No user video, report or credentials are sent to a provider. Prompt responses in English and Polish are diagnostic only.
- A successful process exit does not prove the answer is accurate, grounded, safe, or suitable for an iPhone. The source model card lists English; Polish quality is unverified. A real image/video corpus and actual-device benchmarks must precede integration.
- This runner probe is not the iOS application or an Android app and does not turn on model downloads in the product.

Sources:
https://huggingface.co/HuggingFaceTB/SmolVLM2-256M-Video-Instruct
https://huggingface.co/ggml-org/SmolVLM2-256M-Video-Instruct-GGUF
https://github.com/ggml-org/llama.cpp/blob/6e782a1e679bc9dcc1d9ea65b0f97baa97666008/tools/mtmd/README.md
