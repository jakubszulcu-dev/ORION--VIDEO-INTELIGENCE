"""Read-only readiness check for an x86_64 SELinux-enforcing ORION test host."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from .oci_preflight import WorkerPreflightError, preflight_local_host


def check_selinux_mode() -> None:
    for binary in ("/usr/sbin/getenforce", "/usr/bin/getenforce"):
        if Path(binary).is_file():
            break
    else:
        raise WorkerPreflightError("getenforce is unavailable; SELinux Enforcing is unverified.")
    try:
        mode = subprocess.run(
            [binary],
            check=True,
            text=True,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=3,
            env={"PATH": "/usr/sbin:/usr/bin", "LC_ALL": "C"},
            cwd="/",
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        raise WorkerPreflightError("getenforce failed; SELinux Enforcing is unverified.") from None
    if mode != "Enforcing":
        raise WorkerPreflightError("This host does not report SELinux Enforcing.")


def host_readiness() -> dict[str, str]:
    if sys.platform != "linux" or os.geteuid() == 0:
        raise WorkerPreflightError("Run as a regular user inside an x86_64 Linux guest.")
    if os.uname().machine != "x86_64":
        raise WorkerPreflightError("The test image currently requires x86_64.")
    check_selinux_mode()
    report = preflight_local_host()
    if "selinux" not in report.security_modules:
        raise WorkerPreflightError("Rootless Podman does not report SELinux support.")
    return {
        "status": "HOST_READY_FOR_SYNTHETIC_PROBE",
        "architecture": "x86_64",
        "selinux_mode": "Enforcing",
        "podman_version": report.podman_version,
        "container_isolation": "not tested",
    }


def main() -> int:
    try:
        result = host_readiness()
    except WorkerPreflightError as exc:
        print(f"ORION host not ready: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
