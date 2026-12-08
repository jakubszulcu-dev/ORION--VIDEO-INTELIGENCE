"""Fail-closed local Podman checks. Passing preflight never starts a media job."""

from __future__ import annotations

import json
import os
import re
import selectors
import subprocess
import sys
import time
from dataclasses import dataclass

_PODMAN_INFO = ("/usr/bin/podman", "--remote=false", "info", "--format=json")
_INFO_LIMIT = 128 * 1024
_INFO_DEADLINE = 10.0


class WorkerPreflightError(RuntimeError):
    """The host or supplied kernel evidence cannot prove a required prerequisite."""


@dataclass(frozen=True)
class HostPreflight:
    podman_version: str
    security_modules: tuple[str, ...]


def verify_podman_info(payload: bytes) -> HostPreflight:
    """Check declared prerequisites; this is not effective container attestation."""
    if len(payload) > _INFO_LIMIT:
        raise WorkerPreflightError("Podman information exceeds the allowed size.")
    try:
        info = json.loads(payload)
        host = info["host"]
        security = host["security"]
        version = info["version"]["Version"]
        controllers = host["cgroupControllers"]
    except (ValueError, KeyError, TypeError, RecursionError):
        raise WorkerPreflightError("Podman returned invalid host information.") from None

    if not isinstance(security, dict):
        raise WorkerPreflightError("Podman returned invalid security information.")
    if host.get("os") != "linux" or host.get("serviceIsRemote") is not False:
        raise WorkerPreflightError("The Podman runtime must be local and Linux-based.")
    if security.get("rootless") is not True:
        raise WorkerPreflightError("The Podman runtime must be rootless.")
    if host.get("cgroupVersion") != "v2" or host.get("cgroupManager") != "systemd":
        raise WorkerPreflightError("The worker requires systemd-managed cgroup v2.")
    if (
        not isinstance(controllers, list)
        or not all(isinstance(item, str) for item in controllers)
        or not {"cpu", "memory", "pids"}.issubset(controllers)
    ):
        raise WorkerPreflightError("The required CPU, memory and PID controllers are unavailable.")
    if security.get("seccompEnabled") is not True:
        raise WorkerPreflightError("The host must support seccomp.")
    modules = tuple(
        name for field, name in (("apparmorEnabled", "apparmor"), ("selinuxEnabled", "selinux"))
        if security.get(field) is True
    )
    if not modules:
        raise WorkerPreflightError("The host must support AppArmor or SELinux.")
    match = (
        re.fullmatch(r"(\d{1,3})\.(\d{1,3})\.\d{1,3}(?:[-+][\w.-]{1,48})?", version)
        if isinstance(version, str) else None
    )
    if match is None or tuple(map(int, match.groups())) < (4, 9):
        raise WorkerPreflightError("The worker requires a recognizable Podman version 4.9 or later.")
    return HostPreflight(version, modules)


def preflight_local_host() -> HostPreflight:
    """Call only local Podman info, with bounded output and no inherited credentials."""
    if sys.platform != "linux" or os.geteuid() == 0:
        raise WorkerPreflightError("Use a dedicated non-root Linux worker account.")
    import pwd

    uid = os.geteuid()
    try:
        home = pwd.getpwuid(uid).pw_dir
        env = {
            "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C",
            "HOME": home, "XDG_RUNTIME_DIR": f"/run/user/{uid}",
        }
        end = time.monotonic() + _INFO_DEADLINE
        with subprocess.Popen(
            _PODMAN_INFO, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, shell=False, env=env, cwd="/",
        ) as process:
            try:
                assert process.stdout is not None
                data = bytearray()
                with selectors.DefaultSelector() as selector:
                    selector.register(process.stdout, selectors.EVENT_READ)
                    while True:
                        remaining = end - time.monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise WorkerPreflightError("Podman information timed out.")
                        allowance = min(8192, _INFO_LIMIT + 1 - len(data))
                        block = os.read(process.stdout.fileno(), allowance)
                        if not block:
                            break
                        data.extend(block)
                        if len(data) > _INFO_LIMIT:
                            raise WorkerPreflightError("Podman information exceeds the allowed size.")
                try:
                    status = process.wait(timeout=max(0, end - time.monotonic()))
                except subprocess.TimeoutExpired:
                    raise WorkerPreflightError("Podman information timed out.") from None
                if status != 0:
                    raise WorkerPreflightError("Local Podman could not report host capabilities.")
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
    except (OSError, KeyError, subprocess.SubprocessError):
        raise WorkerPreflightError("Local Podman is missing or could not be queried.") from None
    return verify_podman_info(bytes(data))


def verify_cgroup_limits(
    *, cpu_max: str, memory_max: str, memory_swap_max: str, pids_max: str,
) -> None:
    """Validate values read from the actual canary cgroup by a trusted caller."""
    # cpu.max is quota followed by period in microseconds. memory.swap.max
    # excludes RAM, so total RAM + swap equal to the RAM limit requires zero swap.
    cpu = cpu_max.split()
    if (
        len(cpu) != 2 or any(not re.fullmatch(r"[1-9][0-9]{0,11}", n) for n in cpu)
        or int(cpu[0]) != 2 * int(cpu[1])
    ):
        raise WorkerPreflightError("Effective CPU quota is not two CPUs.")
    if memory_max.strip() != str(2 * 1024**3) or memory_swap_max.strip() != "0":
        raise WorkerPreflightError("Effective memory or swap limit does not match the profile.")
    if pids_max.strip() != "32":
        raise WorkerPreflightError("Effective PID limit does not match the profile.")
