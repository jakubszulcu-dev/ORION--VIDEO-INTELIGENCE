import json
import subprocess
import sys

import pytest

from orion_video import oci_preflight as check


@pytest.fixture
def info():
    return {
        "host": {
            "os": "linux", "serviceIsRemote": False, "cgroupVersion": "v2",
            "cgroupManager": "systemd", "cgroupControllers": ["cpu", "memory", "pids", "io"],
            "security": {
                "rootless": True, "seccompEnabled": True, "apparmorEnabled": True,
                "selinuxEnabled": False,
            },
        },
        "version": {"Version": "4.9.3"},
    }


def encode(info):
    return json.dumps(info).encode()


def test_supported_rootless_host(info):
    report = check.verify_podman_info(encode(info))
    assert report.podman_version == "4.9.3"
    assert report.security_modules == ("apparmor",)


@pytest.mark.parametrize(("container", "key", "value"), [
    ("host", "os", "darwin"),
    ("host", "security", []),
    ("host", "serviceIsRemote", True),
    ("host", "serviceIsRemote", 0),
    ("host", "cgroupVersion", "v1"),
    ("host", "cgroupManager", "cgroupfs"),
    ("host", "cgroupControllers", ["cpu", "memory"]),
    ("host", "cgroupControllers", ["cpu", "memory", "pids", {}]),
    ("host", "cgroupControllers", "cpu,memory,pids"),
    ("security", "rootless", False),
    ("security", "rootless", 1),
    ("security", "seccompEnabled", False),
    ("security", "apparmorEnabled", False),
    ("version", "Version", "4.8.9"),
    ("version", "Version", "fake version\n"),
])
def test_reject_unsupported_host(info, container, key, value):
    target = info["host"]["security"] if container == "security" else info[container]
    target[key] = value
    with pytest.raises(check.WorkerPreflightError):
        check.verify_podman_info(encode(info))


@pytest.mark.parametrize("data", [
    b"not-json", b"[]", b'{"host":null}', b'{"host":{"security":null}}',
    b"[" * 2048, b"\xff", b" " * (128 * 1024 + 1),
])
def test_reject_invalid_or_oversized_info(data):
    with pytest.raises(check.WorkerPreflightError):
        check.verify_podman_info(data)


def test_checks_effective_cgroup_v2_values():
    check.verify_cgroup_limits(
        cpu_max="200000 100000\n", memory_max="2147483648\n",
        memory_swap_max="0\n", pids_max="32\n",
    )


@pytest.mark.parametrize(("key", "value"), [
    ("cpu_max", "max 100000"), ("cpu_max", "100000 100000"), ("cpu_max", "0 0"),
    ("memory_max", "max"), ("memory_max", "2147483649"), ("memory_swap_max", "max"),
    ("memory_swap_max", "1"), ("pids_max", "max"), ("pids_max", "33"),
])
def test_reject_ineffective_limits(key, value):
    limits = {
        "cpu_max": "200000 100000", "memory_max": "2147483648",
        "memory_swap_max": "0", "pids_max": "32",
    }
    limits[key] = value
    with pytest.raises(check.WorkerPreflightError):
        check.verify_cgroup_limits(**limits)


@pytest.fixture
def nonroot(monkeypatch):
    monkeypatch.setattr(check.os, "geteuid", lambda: 1000)
    import pwd
    from types import SimpleNamespace

    monkeypatch.setattr(pwd, "getpwuid", lambda uid: SimpleNamespace(pw_dir="/home/test"))


def test_reject_missing_runtime_without_fallback(monkeypatch, nonroot):
    def missing(command, **kwargs):
        assert tuple(command) == check._PODMAN_INFO
        raise FileNotFoundError

    monkeypatch.setattr(check.subprocess, "Popen", missing)
    with pytest.raises(check.WorkerPreflightError, match="missing"):
        check.preflight_local_host()


def test_nonroot_info_is_local_and_does_not_inherit_credentials(monkeypatch, nonroot, info):
    real_popen = subprocess.Popen
    monkeypatch.setenv("CONTAINER_HOST", "tcp://example.invalid:8000")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "not-a-real-credential")

    def simulated_info(command, **kwargs):
        assert tuple(command) == check._PODMAN_INFO
        assert set(kwargs["env"]) == {"PATH", "LC_ALL", "HOME", "XDG_RUNTIME_DIR"}
        return real_popen([sys.executable, "-c", f"print({json.dumps(info)!r})"], **kwargs)

    monkeypatch.setattr(check.subprocess, "Popen", simulated_info)
    assert check.preflight_local_host().podman_version == "4.9.3"


@pytest.mark.parametrize(("program", "expected"), [
    ("import time; time.sleep(20)", "timed out"),
    ("import os, time; os.close(1); time.sleep(20)", "timed out"),
    ("print('x' * 131073)", "allowed size"),
    ("raise SystemExit(2)", "could not report"),
])
def test_bad_info_command_is_stopped(monkeypatch, nonroot, program, expected):
    real_popen = subprocess.Popen
    children = []

    def simulate(command, **kwargs):
        process = real_popen([sys.executable, "-c", program], **kwargs)
        children.append(process)
        return process

    monkeypatch.setattr(check.subprocess, "Popen", simulate)
    monkeypatch.setattr(check, "_INFO_DEADLINE", 0.3 if "sleep" in program else 5.0)
    with pytest.raises(check.WorkerPreflightError, match=expected):
        check.preflight_local_host()
    assert len(children) == 1 and children[0].poll() is not None
