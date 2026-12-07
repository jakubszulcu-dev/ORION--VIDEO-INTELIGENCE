# Third-party agent guidance

The following are vendored reference materials, not trusted executable programs. Read each `SKILL.md`, validate its applicability, and independently verify every command, tool, version, and claim before use.

Four defensive skills are copied verbatim from `mukul975/Anthropic-Cybersecurity-Skills` at commit `54a798831d2266a3ca61ce68a7acb80b81160d57`, under Apache-2.0. The upstream project explicitly states it is community-created and is not affiliated with Anthropic. The upstream Apache license text is included once in `THIRD_PARTY_APACHE-2.0_LICENSE` for the copied files.

Included: container hardening, container image hardening, indirect prompt-injection defense, and privacy impact assessment. No offensive/SSRF exploitation skill or executable upstream script was copied or run. Some skills contain example commands requiring sudo or installing third-party packages; those are reference examples only and must never be run automatically. Generic Docker examples do not override ORION's Trixie/FFmpeg and sandbox design.

The harness checklist under `docs/third_party/awesome-harness-engineering/` is copied from `ai-boost/awesome-harness-engineering` at commit `d1d59d67a42800619cf8fdd0e6d7ec84298e9e5b`, under CC0 1.0.

These materials are advisory only; they do not prove product security or legal compliance.


**Important safety warning:** The upstream container-hardening skill includes host-audit examples using host networking/PID namespaces and a Docker socket mount. The image-hardening skill also shows a Docker socket mount for scanner use. These are upstream audit examples, not ORION worker launch commands. Never copy them into the media worker profile. ORION explicitly forbids host network/PID/IPC, runtime socket mounts, privileged mode, and broad host mounts. The prompt-injection skill's package-install commands are optional setup examples; do not install them or download models without a separate dependency, license, privacy, and cost review.
