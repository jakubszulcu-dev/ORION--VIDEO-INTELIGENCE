"""Diagnostic-only rootless OCI smoke test. Never takes user media or images from URLs."""

from __future__ import annotations

import hashlib
import json
import re
import socket
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

from orion_video.oci_plan import plan_frames, plan_probe
from orion_video.oci_preflight import preflight_local_host, verify_cgroup_limits

_PODMAN = ["/usr/bin/podman", "--remote=false"]
_PLACEHOLDER = "registry.invalid/orion/ci@sha256:" + "0" * 64
# One second of a 16x16 monochrome YUV4MPEG2 stream; generated below without tools.
_HEADER = b"YUV4MPEG2 W16 H16 F4:1 Ip A1:1 C420jpeg\n"
_FRAME = b"FRAME\n" + bytes([16]) * 256 + bytes([128]) * 128
_CANARY = r"""
set -eu
test "$(id -u):$(id -g)" = 10001:10001
test -r /orion-input
test ! -e "$1"
if (printf x >> /orion-input) 2>/dev/null; then exit 31; fi
printf x > /orion-output/canary
awk '$2=="/" && $4 ~ /(^|,)ro(,|$)/ {ok=1} END {exit !ok}' /proc/mounts
awk 'NR>2 && $1!="lo:" {bad=1} END {exit bad}' /proc/net/dev
# The host binds this ephemeral TCP port and keeps listening during the check.
# Bash supplies the TCP attempt; timeout's own failure is not accepted as proof.
set +e
timeout 3 /bin/bash -c 'echo probe > "/dev/tcp/127.0.0.1/$1"' _ "$2" 2>/dev/null
result=$?
set -e
test "$result" = 1
awk '/^(NoNewPrivs|Seccomp|CapEff):/ {print $1, $2}' /proc/self/status
printf 'LSM: '; cat /proc/self/attr/current; printf '\n'
for key in cpu.max memory.max memory.swap.max pids.max; do
    printf '%s: ' "$key"; cat "/sys/fs/cgroup/$key"
done
"""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def podman(*args: str, timeout: int = 20, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [*_PODMAN, *args], check=check, timeout=timeout, text=True,
        stdin=subprocess.DEVNULL, capture_output=True,
    )


def run_container(
    plan: list[str], image_id: str, *, start_deadline: int = 25, expect_timeout: bool = False,
) -> str:
    name = "orion-ci-" + uuid.uuid4().hex
    plan = plan.copy()
    plan[plan.index(_PLACEHOLDER)] = image_id
    plan[3:3] = ["--name", name]
    try:
        podman(*plan[2:])
        try:
            result = podman("start", "--attach", name, timeout=start_deadline)
        except subprocess.TimeoutExpired:
            if not expect_timeout:
                raise
            state = json.loads(podman("inspect", name).stdout)[0]["State"]
            require(state["Running"] is True, "Timeout did not occur on a running container.")
            return ""
        require(not expect_timeout, "Timeout fixture exited before its deadline.")
        return result.stdout
    finally:
        exists = podman("container", "exists", name, check=False).returncode
        if exists == 0:
            podman("rm", "--force", "--time", "0", name)
        require(
            podman("container", "exists", name, check=False).returncode == 1,
            "The synthetic container could not be confirmed removed.",
        )


def main(image_id_path: Path) -> None:
    host = preflight_local_host()
    image_id = image_id_path.read_text(encoding="ascii").strip()
    require(bool(re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}", image_id)), "Invalid local image ID.")
    with tempfile.TemporaryDirectory(prefix="orion-ci-") as directory:
        root = Path(directory)
        source = root / "synthetic.y4m"
        source.write_bytes(_HEADER + _FRAME * 4)
        source.chmod(0o600)
        digest = hashlib.sha256(source.read_bytes()).digest()
        sibling = root / "not-mounted.txt"
        sibling.write_text("public test marker", encoding="ascii")
        canary_dir = root / "canary"
        canary_dir.mkdir(mode=0o700)
        canary = plan_frames(_PLACEHOLDER, source, canary_dir, interval_seconds=0.25, frame_count=4)
        entry = canary.index("--entrypoint=/usr/bin/ffmpeg")
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            raw = run_container(
                canary[:entry] + [
                    "--entrypoint=/bin/sh", _PLACEHOLDER, "-c", _CANARY,
                    "canary", str(sibling), str(listener.getsockname()[1]),
                ],
                image_id,
            )
        facts = dict(line.split(":", 1) for line in raw.splitlines() if ":" in line)
        facts = {k: v.strip() for k, v in facts.items()}
        for key, expected in {"NoNewPrivs": "1", "Seccomp": "2", "CapEff": "0000000000000000"}.items():
            require(facts.get(key) == expected, f"Unexpected kernel security status for {key}.")
        label = facts.get("LSM", "")
        enforced = (
            ("apparmor" in host.security_modules and label.endswith(" (enforce)"))
            or ("selinux" in host.security_modules and ":container_t:" in label)
        )
        require(enforced, "An enforced container LSM label was not observed.")
        verify_cgroup_limits(
            cpu_max=facts["cpu.max"], memory_max=facts["memory.max"],
            memory_swap_max=facts["memory.swap.max"], pids_max=facts["pids.max"],
        )
        require((canary_dir / "canary").read_bytes() == b"x", "Output mount was not writable.")
        require(hashlib.sha256(source.read_bytes()).digest() == digest, "Input changed.")
        print("PASS: effective security, network isolation, binds, UID and cgroup limits")

        probe = plan_probe(_PLACEHOLDER, source)
        meta = json.loads(run_container(probe, image_id))
        require(
            any(s.get("width") == 16 and s.get("height") == 16 for s in meta["streams"]),
            "Unexpected media metadata.",
        )
        frames = root / "frames"
        frames.mkdir(mode=0o700)
        run_container(
            plan_frames(_PLACEHOLDER, source, frames, interval_seconds=0.25, frame_count=4),
            image_id,
        )
        files = sorted(frames.glob("*.jpg"))
        require(len(files) == 4 and all(p.stat().st_size > 0 for p in files), "Expected four frames.")
        print("PASS: FFprobe and four FFmpeg frames from synthetic media")

        entry = probe.index("--entrypoint=/usr/bin/ffprobe")
        run_container(
            probe[:entry] + ["--entrypoint=/usr/bin/sleep", _PLACEHOLDER, "60"],
            image_id, start_deadline=5, expect_timeout=True,
        )
        print("PASS: timed-out running container removed")


if __name__ == "__main__":
    try:
        main(Path(sys.argv[1]))
    except subprocess.CalledProcessError as exc:
        # Diagnostic output contains only synthetic data and runtime errors.
        print(exc.stderr, file=sys.stderr)
        raise
